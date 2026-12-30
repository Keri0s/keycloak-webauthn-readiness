"""PostgreSQL + signed callback integration check for A1 and A2 (session rotation / anti-fixation)."""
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
    "tmp/check_a1_a2.py",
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


def signed_callback(browser, *, key, issuer, subject, sid, state_prefix):
    state = f"{state_prefix}-state"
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
    pre_callback_key = pending.session_key
    assert pre_callback_key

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
    id_token = jwt.encode(
        {"alg": "RS256", "kid": "a1-a2-probe"},
        claims,
        key,
        algorithms=["RS256"],
    )
    token_response = {
        "access_token": "synthetic-a1-a2-access",
        "token_type": "Bearer",
        "id_token": id_token,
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
            {"state": state, "code": "synthetic-a1-a2-code"},
            secure=True,
        )
    exchange.assert_called_once()
    assert exchange.call_args.kwargs["code_verifier"] == verifier
    post_callback_key = browser.cookies[settings.SESSION_COOKIE_NAME].value
    return response, pre_callback_key, post_callback_key


def run_a1():
    prefix = f"probe-a1-{uuid4().hex}"
    started_at = timezone.now().isoformat()
    print(f"\nA1 started_at={started_at}")
    session_keys = set()
    key = RSAKey.generate_key(2048, parameters={"kid": "a1-a2-probe"})

    sub_a_u1 = f"{prefix}-sub-a-u1"
    sub_a_u2 = f"{prefix}-sub-a-u2"
    sub_b_u2 = f"{prefix}-sub-b-u2"
    sid_1 = f"{prefix}-s01"

    try:
        with transaction.atomic():
            u1 = User.objects.create_user(username=f"{prefix}-u1", email="u1@example.test", password=None)
            u2 = User.objects.create_user(username=f"{prefix}-u2", email="u2@example.test", password=None)
            ExternalIdentity.objects.create(issuer=ISSUER_A, subject=sub_a_u1, user=u1)
            ExternalIdentity.objects.create(issuer=ISSUER_A, subject=sub_a_u2, user=u2)
            ExternalIdentity.objects.create(issuer=ISSUER_B, subject=sub_b_u2, user=u2)

        assert not connection.in_atomic_block
        scoped_groups = OIDCSessionGroup.objects.filter(
            issuer__in=[ISSUER_A, ISSUER_B],
            sid__startswith=prefix,
        )
        assert scoped_groups.count() == 0

        browser = Client(HTTP_HOST="app.readiness.test")
        response, pre_key, d_new_key = signed_callback(
            browser,
            key=key,
            issuer=ISSUER_A,
            subject=sub_a_u1,
            sid=sid_1,
            state_prefix=prefix,
        )
        session_keys.update({pre_key, d_new_key})
        assert not connection.in_atomic_block

        assert response.status_code == 302
        assert response.headers["Location"] == "/private/"

        new_group_count = scoped_groups.count()
        scoped_bindings = SessionBinding.objects.select_related("group", "user").filter(
            group__in=scoped_groups,
        )
        new_binding_count = scoped_bindings.count()
        assert new_group_count == 1
        assert new_binding_count == 1

        binding = scoped_bindings.get()
        stored_session = Session.objects.get(session_key=d_new_key)
        assert binding.session_key == d_new_key
        assert binding.revoked_at is None
        assert binding.expires_at == stored_session.expire_date
        assert binding.user_id == u1.pk
        assert binding.group.issuer == ISSUER_A
        assert binding.group.client_id == CLIENT_ID
        assert binding.group.subject == sub_a_u1
        assert binding.group.sid == sid_1
        assert binding.group.revoked_at is None

        assert backend_user(d_new_key).pk == u1.pk
        priv = probe_private(d_new_key, ISSUER_A)
        assert priv.status_code == 200
        assert priv.wsgi_request.user.pk == u1.pk
        assert "no-store" in priv.headers["Cache-Control"]

        print("A1 callback=302 new_group_count=1 new_binding_count=1 D-NEW=ALLOW/200 resolved_user=U1: PASS")
        observed = {
            "callback_http": 302,
            "new_group_count": 1,
            "new_binding_count": 1,
            "binding_matches": {
                "issuer_id": "KC-A",
                "client_id": CLIENT_ID,
                "subject": "SUB-A-U1",
                "sid": "S01",
                "user_id": "U1",
                "django_session_ref": "D-NEW",
            },
            "django_session_states": {"D-NEW": "AUTHENTICATED"},
            "access": {"D-NEW": "ALLOW"},
            "protected_http": {"D-NEW": 200},
            "resolved_user": {"D-NEW": "U1"},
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

    return {
        "case": "A1",
        "started_at": started_at,
        "finished_at": timezone.now().isoformat(),
        "status": "PASS",
        "observed": observed,
    }


def run_a2():
    prefix = f"probe-a2-{uuid4().hex}"
    started_at = timezone.now().isoformat()
    print(f"\nA2 started_at={started_at}")
    session_keys = set()
    key = RSAKey.generate_key(2048, parameters={"kid": "a1-a2-probe"})

    sub_a_u1 = f"{prefix}-sub-a-u1"
    sub_a_u2 = f"{prefix}-sub-a-u2"
    sub_b_u2 = f"{prefix}-sub-b-u2"
    sid_1 = f"{prefix}-s01"

    try:
        with transaction.atomic():
            u1 = User.objects.create_user(username=f"{prefix}-u1", email="u1@example.test", password=None)
            u2 = User.objects.create_user(username=f"{prefix}-u2", email="u2@example.test", password=None)
            ExternalIdentity.objects.create(issuer=ISSUER_A, subject=sub_a_u1, user=u1)
            ExternalIdentity.objects.create(issuer=ISSUER_A, subject=sub_a_u2, user=u2)
            ExternalIdentity.objects.create(issuer=ISSUER_B, subject=sub_b_u2, user=u2)

        # Pre-existing anonymous session D-TEMP (simulating pre-login / attacker-planted session ID).
        browser = Client(HTTP_HOST="app.readiness.test")
        d_temp = browser.session
        d_temp["pre_login_marker"] = "anonymous"
        d_temp.save()
        d_temp_key = d_temp.session_key
        assert d_temp_key
        session_keys.add(d_temp_key)

        assert Session.objects.filter(session_key=d_temp_key).exists()
        assert not backend_user(d_temp_key).is_authenticated
        assert probe_private(d_temp_key, ISSUER_A).status_code == 403

        response, pre_key, d_new_key = signed_callback(
            browser,
            key=key,
            issuer=ISSUER_A,
            subject=sub_a_u1,
            sid=sid_1,
            state_prefix=prefix,
        )
        session_keys.add(d_new_key)
        assert pre_key == d_temp_key
        assert not connection.in_atomic_block

        assert response.status_code == 302
        assert response.headers["Location"] == "/private/"

        # Core A2 anti-fixation assertions (compare keys internally, never export raw keys).
        session_key_rotated = d_new_key != d_temp_key
        assert session_key_rotated, "Session key must rotate upon verified login"
        assert not Session.objects.filter(session_key=d_temp_key).exists(), "Old D-TEMP session record must be deleted"
        assert Session.objects.filter(session_key=d_new_key).exists()

        old_binding_count = SessionBinding.objects.filter(session_key=d_temp_key).count()
        active_old_binding_count = SessionBinding.objects.filter(
            session_key=d_temp_key,
            revoked_at__isnull=True,
        ).count()
        assert old_binding_count == 0
        assert active_old_binding_count == 0

        binding = SessionBinding.objects.select_related("group").get(user=u1)
        assert binding.session_key == d_new_key
        assert binding.revoked_at is None

        assert not backend_user(d_temp_key).is_authenticated
        assert backend_user(d_new_key).pk == u1.pk

        old_priv = probe_private(d_temp_key, ISSUER_A)
        new_priv = probe_private(d_new_key, ISSUER_A)
        assert old_priv.status_code == 403
        assert not old_priv.wsgi_request.user.is_authenticated
        assert new_priv.status_code == 200
        assert new_priv.wsgi_request.user.pk == u1.pk

        print(
            "A2 session_key_rotated=True old_session_deleted=True "
            "D-TEMP=DENY/403 D-NEW=ALLOW/200: PASS"
        )
        observed = {
            "callback_http": 302,
            "session_key_rotated": True,
            "old_django_session_deleted": True,
            "active_binding_session_refs": ["D-NEW"],
            "active_binding_count_for_old_session": 0,
            "django_session_states": {
                "D-TEMP": "NO_AUTHENTICATED_SESSION",
                "D-NEW": "AUTHENTICATED",
            },
            "access": {"D-TEMP": "DENY", "D-NEW": "ALLOW"},
            "protected_http": {"D-TEMP": 403, "D-NEW": 200},
            "resolved_user": {"D-TEMP": None, "D-NEW": "U1"},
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

    return {
        "case": "A2",
        "started_at": started_at,
        "finished_at": timezone.now().isoformat(),
        "status": "PASS",
        "observed": observed,
    }


a1_res = run_a1()
a2_res = run_a2()
payload = {
    "suite": "A1_A2",
    "python": sys.version.split()[0],
    "django": django.get_version(),
    "database": connection.vendor,
    "source_bundle_sha256": bundle_sha256,
    "cases": [a1_res, a2_res],
}
(out_dir / "a1_a2_results.json").write_text(
    json.dumps(payload, indent=2, ensure_ascii=False),
    encoding="utf-8",
)
print("\nA1 and A2: ALL CHECKS PASSED; cleanup verified.")
