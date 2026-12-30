"""PostgreSQL + signed callback integration check for A9b (persisted SID revocation marker without group)."""
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import django
from django.conf import settings
from django.contrib.auth import get_user, get_user_model
from django.contrib.sessions.backends.db import SessionStore
from django.contrib.sessions.models import Session
from django.db import connection, transaction
from django.test import Client, RequestFactory, override_settings
from django.utils import timezone
from joserfc import jwt
from joserfc.jwk import RSAKey

from authn.models import (
    ExternalIdentity,
    OIDCSessionGroup,
    SessionBinding,
    SIDRevocationMarker,
)
from config.oidc import oauth

assert connection.vendor == "postgresql"
assert connection.get_autocommit()
assert not connection.in_atomic_block

User = get_user_model()
CLIENT_ID = "app-lab"
ISSUER_A = "https://auth.readiness.test:9443/realms/issuer-a"
ISSUER_B = "https://auth.readiness.test:9443/realms/issuer-b"

project_root = Path(settings.BASE_DIR).parents[1]
out_dir = project_root / os.environ.get(
    "SESSION_5CASES_OUT_DIR",
    "docs/validation/session-5cases-2026-12-30",
)
out_dir.mkdir(parents=True, exist_ok=True)

source_files = (
    "apps/lab/authn/models.py",
    "apps/lab/authn/services.py",
    "apps/lab/authn/permissions.py",
    "apps/lab/authn/transactions.py",
    "apps/lab/authn/views.py",
    "apps/lab/config/oidc.py",
    "tmp/check_a9b.py",
)
source_hash = hashlib.sha256()
for rel in source_files:
    source_hash.update(rel.encode("utf-8"))
    source_hash.update((project_root / rel).read_bytes())
bundle_sha256 = source_hash.hexdigest()

print(f"Python={sys.version.split()[0]} Django={django.get_version()}")
print(f"Database={connection.vendor}")
print(f"Source bundle SHA256={bundle_sha256}")


def backend_user(session_key):
    req = RequestFactory().get("/")
    req.session = SessionStore(session_key=session_key)
    return get_user(req)


def probe_private(session_key, issuer):
    with override_settings(
        OIDC_ISSUER=issuer,
        OIDC_CLIENT_ID=CLIENT_ID,
        DEBUG=False,
    ):
        browser = Client(HTTP_HOST="app.readiness.test")
        browser.cookies[settings.SESSION_COOKIE_NAME] = session_key
        return browser.get("/private/", secure=True)


def run_signed_callback(browser, *, key, issuer, subject, sid, state_label):
    state = f"{state_label}-state"
    nonce = uuid4().hex
    verifier = uuid4().hex + uuid4().hex

    pending = browser.session
    pending[f"_state_keycloak_{state}"] = {
        "exp": time.time() + 240,
        "data": {
            "nonce": nonce,
            "code_verifier": verifier,
            "redirect_uri": settings.OIDC_REDIRECT_URI,
        },
    }
    pending.save()

    now = int(time.time())
    claims = {
        "iss": issuer,
        "aud": CLIENT_ID,
        "sub": subject,
        "sid": sid,
        "nonce": nonce,
        "iat": now,
        "exp": now + 120,
    }
    token_response = {
        "access_token": "synthetic-a9b-access",
        "token_type": "Bearer",
        "id_token": jwt.encode(
            {"alg": "RS256", "kid": "a9b-probe"},
            claims,
            key,
            algorithms=["RS256"],
        ),
    }
    metadata = {
        "issuer": issuer,
        "id_token_signing_alg_values_supported": ["RS256"],
    }
    jwks = {"keys": [key.as_dict(private=False)]}

    with (
        override_settings(
            OIDC_ISSUER=issuer,
            OIDC_CLIENT_ID=CLIENT_ID,
            DEBUG=False,
        ),
        patch.object(oauth.keycloak, "load_server_metadata", return_value=metadata),
        patch.object(oauth.keycloak, "fetch_jwk_set", return_value=jwks),
        patch.object(oauth.keycloak, "fetch_access_token", return_value=token_response) as exchange,
    ):
        response = browser.get(
            "/auth/callback/",
            {"state": state, "code": "synthetic-a9b-code"},
            secure=True,
        )
    exchange.assert_called_once()
    cookie = browser.cookies.get(settings.SESSION_COOKIE_NAME)
    current_key = cookie.value if cookie is not None else pending.session_key
    return response, pending.session_key, current_key


prefix = f"probe-a9b-{uuid4().hex}"
started_at = timezone.now().isoformat()
print(f"A9b started_at={started_at}")

sub_a_u1 = f"{prefix}-sub-a-u1"
sub_a_u2 = f"{prefix}-sub-a-u2"
sub_b_u2 = f"{prefix}-sub-b-u2"
sid_1 = f"{prefix}-s01"
sid_2 = f"{prefix}-s02"
session_keys = set()
key = RSAKey.generate_key(2048, parameters={"kid": "a9b-probe"})

try:
    # Fixture revoked_sid_without_group: M01 persisted for S01 while NO group exists yet.
    with transaction.atomic():
        u1 = User.objects.create_user(username=f"{prefix}-u1", email="u1@example.test", password=None)
        u2 = User.objects.create_user(username=f"{prefix}-u2", email="u2@example.test", password=None)
        ExternalIdentity.objects.create(issuer=ISSUER_A, subject=sub_a_u1, user=u1)
        ExternalIdentity.objects.create(issuer=ISSUER_A, subject=sub_a_u2, user=u2)
        ExternalIdentity.objects.create(issuer=ISSUER_B, subject=sub_b_u2, user=u2)
        marker = SIDRevocationMarker.objects.create(
            issuer=ISSUER_A,
            client_id=CLIENT_ID,
            sid=sid_1,
        )
        initial_marker_revoked_at = marker.revoked_at

    assert not connection.in_atomic_block

    # Step 1: ASSERT_TARGET_GROUP_ABSENT
    assert not OIDCSessionGroup.objects.filter(
        issuer=ISSUER_A,
        client_id=CLIENT_ID,
        sid=sid_1,
    ).exists()

    # Step 2: COMPLETE_VERIFIED_LOGIN with revoked S01 -> D-CANDIDATE rejected (403)
    browser_s01 = Client(HTTP_HOST="app.readiness.test")
    d_pending_session = browser_s01.session
    d_pending_session["pending"] = True
    d_pending_session.save()
    d_pending_key = d_pending_session.session_key
    session_keys.add(d_pending_key)

    resp_s01, _, d_candidate_key = run_signed_callback(
        browser_s01,
        key=key,
        issuer=ISSUER_A,
        subject=sub_a_u1,
        sid=sid_1,
        state_label=f"{prefix}-s01",
    )
    session_keys.add(d_candidate_key)
    assert not connection.in_atomic_block

    assert resp_s01.status_code == 403
    assert OIDCSessionGroup.objects.filter(
        issuer=ISSUER_A,
        client_id=CLIENT_ID,
        sid=sid_1,
    ).count() == 0
    assert SessionBinding.objects.filter(user=u1).count() == 0
    marker.refresh_from_db()
    assert marker.revoked_at == initial_marker_revoked_at

    # Step 3: CHECK_PROTECTED_ACCESS [D-PENDING, D-CANDIDATE]
    assert probe_private(d_pending_key, ISSUER_A).status_code == 403
    assert probe_private(d_candidate_key, ISSUER_A).status_code == 403
    assert not backend_user(d_candidate_key).is_authenticated

    # Step 4: COMPLETE_VERIFIED_LOGIN with fresh S02 -> D-NEW-S02 accepted!
    browser_s02 = Client(HTTP_HOST="app.readiness.test")
    resp_s02, pre_s02_key, d_new_s02_key = run_signed_callback(
        browser_s02,
        key=key,
        issuer=ISSUER_A,
        subject=sub_a_u1,
        sid=sid_2,
        state_label=f"{prefix}-s02",
    )
    session_keys.update({pre_s02_key, d_new_s02_key})
    assert not connection.in_atomic_block

    assert resp_s02.status_code == 302
    assert resp_s02.headers["Location"] == "/private/"

    # Step 5 & 6: CHECK_DJANGO_SESSION_STORAGE & CHECK_PROTECTED_ACCESS
    assert OIDCSessionGroup.objects.filter(
        issuer=ISSUER_A,
        client_id=CLIENT_ID,
        sid=sid_1,
    ).count() == 0
    assert OIDCSessionGroup.objects.filter(
        issuer=ISSUER_A,
        client_id=CLIENT_ID,
        sid=sid_2,
        revoked_at__isnull=True,
    ).count() == 1
    assert SIDRevocationMarker.objects.filter(
        issuer=ISSUER_A,
        client_id=CLIENT_ID,
        sid=sid_1,
    ).exists()

    assert not backend_user(d_candidate_key).is_authenticated
    assert backend_user(d_new_s02_key).pk == u1.pk

    assert probe_private(d_pending_key, ISSUER_A).status_code == 403
    assert probe_private(d_candidate_key, ISSUER_A).status_code == 403
    s02_priv = probe_private(d_new_s02_key, ISSUER_A)
    assert s02_priv.status_code == 200
    assert s02_priv.wsgi_request.user.pk == u1.pk

    print(
        "A9b S01_callback=403 S01_groups=0 marker_preserved=True "
        "D-PENDING=403 D-CANDIDATE=403 D-NEW-S02=200: PASS"
    )
    observed = {
        "active_group_count_for_revoked_sid": 0,
        "authenticated_session_issued_for_s01": False,
        "revocation_marker_preserved": True,
        "old_callback_authorization_outcome": "REJECTED",
        "old_callback_http": 403,
        "new_sid_login_outcome": "ACCEPTED",
        "new_sid_callback_http": 302,
        "django_session_states": {
            "D-CANDIDATE": "NO_AUTHENTICATED_SESSION",
            "D-NEW-S02": "AUTHENTICATED",
        },
        "access": {
            "D-PENDING": "DENY",
            "D-CANDIDATE": "DENY",
            "D-NEW-S02": "ALLOW",
        },
        "protected_http": {
            "D-PENDING": 403,
            "D-CANDIDATE": 403,
            "D-NEW-S02": 200,
        },
        "probe_data_cleaned": True,
    }
finally:
    with transaction.atomic():
        scoped = SessionBinding.objects.filter(user__username__startswith=prefix)
        session_keys.update(scoped.values_list("session_key", flat=True))
        Session.objects.filter(session_key__in=session_keys).delete()
        scoped.delete()
        OIDCSessionGroup.objects.filter(sid__startswith=prefix).delete()
        SIDRevocationMarker.objects.filter(sid__startswith=prefix).delete()
        User.objects.filter(username__startswith=prefix).delete()
    assert not Session.objects.filter(session_key__in=session_keys).exists()
    assert not SessionBinding.objects.filter(session_key__in=session_keys).exists()
    assert not OIDCSessionGroup.objects.filter(sid__startswith=prefix).exists()
    assert not SIDRevocationMarker.objects.filter(sid__startswith=prefix).exists()
    assert not User.objects.filter(username__startswith=prefix).exists()

payload = {
    "case": "A9b",
    "started_at": started_at,
    "finished_at": timezone.now().isoformat(),
    "python": sys.version.split()[0],
    "django": django.get_version(),
    "database": connection.vendor,
    "source_bundle_sha256": bundle_sha256,
    "status": "PASS",
    "observed": observed,
}
(out_dir / "a9b_results.json").write_text(
    json.dumps(payload, indent=2, ensure_ascii=False),
    encoding="utf-8",
)
print("A9b: ALL CHECKS PASSED; cleanup verified.")
