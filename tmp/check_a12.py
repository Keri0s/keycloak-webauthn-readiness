"""PostgreSQL + signed callback integration check for A12 (reject unlinked identity despite matching email)."""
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
    "tmp/check_a12.py",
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


def run_signed_callback(*, key, issuer, subject, sid, email_claim, state_label):
    browser = Client(HTTP_HOST="app.readiness.test")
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
        "email": email_claim,
        "email_verified": True,
        "nonce": nonce,
        "iat": now,
        "exp": now + 120,
    }
    token_response = {
        "access_token": "synthetic-a12-access",
        "token_type": "Bearer",
        "id_token": jwt.encode(
            {"alg": "RS256", "kid": "a12-probe"},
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
            {"state": state, "code": "synthetic-a12-code"},
            secure=True,
        )
    exchange.assert_called_once()
    cookie = browser.cookies.get(settings.SESSION_COOKIE_NAME)
    current_key = cookie.value if cookie is not None else pending.session_key
    return response, pending.session_key, current_key


prefix = f"probe-a12-{uuid4().hex}"
started_at = timezone.now().isoformat()
print(f"A12 started_at={started_at}")

sub_a_u1 = f"{prefix}-sub-a-u1"
sub_a_u2 = f"{prefix}-sub-a-u2"
sub_b_u2 = f"{prefix}-sub-b-u2"
sub_b_u1_unknown = f"{prefix}-sub-b-u1"
sid_10 = f"{prefix}-s10"
sid_control = f"{prefix}-s-control"
u1_email = f"{prefix}-u1@example.test"
u2_email = f"{prefix}-u2@example.test"
session_keys = set()
key = RSAKey.generate_key(2048, parameters={"kid": "a12-probe"})

try:
    with transaction.atomic():
        u1 = User.objects.create_user(username=f"{prefix}-u1", email=u1_email, password=None)
        u2 = User.objects.create_user(username=f"{prefix}-u2", email=u2_email, password=None)
        ExternalIdentity.objects.create(issuer=ISSUER_A, subject=sub_a_u1, user=u1)
        ExternalIdentity.objects.create(issuer=ISSUER_A, subject=sub_a_u2, user=u2)
        ExternalIdentity.objects.create(issuer=ISSUER_B, subject=sub_b_u2, user=u2)

    assert not connection.in_atomic_block
    before_user_pks = list(User.objects.order_by("pk").values_list("pk", flat=True))
    before_ext_pks = list(ExternalIdentity.objects.order_by("pk").values_list("pk", flat=True))
    before_group_count = OIDCSessionGroup.objects.filter(sid__startswith=prefix).count()
    before_binding_count = SessionBinding.objects.filter(user__in=[u1, u2]).count()
    assert before_group_count == 0
    assert before_binding_count == 0

    # A12 target step: signed token from KC-B with unlinked SUB-B-U1, carrying U1's exact verified email!
    resp, pre_key, d_candidate_key = run_signed_callback(
        key=key,
        issuer=ISSUER_B,
        subject=sub_b_u1_unknown,
        sid=sid_10,
        email_claim=u1_email,
        state_label=f"{prefix}-unknown",
    )
    session_keys.update({pre_key, d_candidate_key})
    assert not connection.in_atomic_block

    assert resp.status_code == 403
    after_user_pks = list(User.objects.order_by("pk").values_list("pk", flat=True))
    after_ext_pks = list(ExternalIdentity.objects.order_by("pk").values_list("pk", flat=True))
    assert after_user_pks == before_user_pks, "Must not JIT-create a new user"
    assert after_ext_pks == before_ext_pks, "Must not auto-link ExternalIdentity by email"
    assert not ExternalIdentity.objects.filter(issuer=ISSUER_B, user=u1).exists()
    assert OIDCSessionGroup.objects.filter(sid__startswith=prefix).count() == 0
    assert SessionBinding.objects.filter(user__in=[u1, u2]).count() == 0
    assert not backend_user(d_candidate_key).is_authenticated

    priv = probe_private(d_candidate_key, ISSUER_B)
    assert priv.status_code == 403
    assert not priv.wsgi_request.user.is_authenticated

    # Positive control on the SAME issuer KC-B (SUB-B-U2 is pre-linked to U2) to prove rejection was not a KC-B setup error.
    ctrl_resp, ctrl_pre_key, ctrl_key = run_signed_callback(
        key=key,
        issuer=ISSUER_B,
        subject=sub_b_u2,
        sid=sid_control,
        email_claim=u2_email,
        state_label=f"{prefix}-control",
    )
    session_keys.update({ctrl_pre_key, ctrl_key})
    assert ctrl_resp.status_code == 302
    ctrl_priv = probe_private(ctrl_key, ISSUER_B)
    assert ctrl_priv.status_code == 200
    assert ctrl_priv.wsgi_request.user.pk == u2.pk
    # And D-CANDIDATE remains denied after positive control!
    assert probe_private(d_candidate_key, ISSUER_B).status_code == 403

    print(
        "A12 unknown_sub_with_matching_email=403 new_users=0 new_identities=0 "
        "new_groups=0 new_bindings=0 D-CANDIDATE=DENY/403 control_KC_B_U2=200: PASS"
    )
    observed = {
        "login_outcome": "REJECTED",
        "callback_http": 403,
        "new_user_count": 0,
        "new_external_identity_count": 0,
        "linked_to_existing_user_by_email": False,
        "existing_user_ids_unchanged": ["U1", "U2"],
        "new_group_count": 0,
        "new_binding_count": 0,
        "authenticated_session_issued": False,
        "django_session_states": {"D-CANDIDATE": "NO_AUTHENTICATED_SESSION"},
        "access": {"D-CANDIDATE": "DENY"},
        "protected_http": {"D-CANDIDATE": 403},
        "resolved_user": {"D-CANDIDATE": None},
        "positive_control_kc_b_u2": {"callback_http": 302, "protected_http": 200},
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
    assert not User.objects.filter(username__startswith=prefix).exists()

payload = {
    "case": "A12",
    "started_at": started_at,
    "finished_at": timezone.now().isoformat(),
    "python": sys.version.split()[0],
    "django": django.get_version(),
    "database": connection.vendor,
    "source_bundle_sha256": bundle_sha256,
    "status": "PASS",
    "observed": observed,
}
(out_dir / "a12_results.json").write_text(
    json.dumps(payload, indent=2, ensure_ascii=False),
    encoding="utf-8",
)
print("A12: ALL CHECKS PASSED; cleanup verified.")
