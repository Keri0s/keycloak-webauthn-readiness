"""PostgreSQL integration check for A13a (SID revocation isolated to target client_id, preserving app-other)."""
import hashlib
import json
import os
import sys
from pathlib import Path
from uuid import uuid4

import django
from django.conf import settings
from django.contrib.auth import get_user, get_user_model
from django.contrib.auth.models import AnonymousUser
from django.contrib.sessions.backends.db import SessionStore
from django.contrib.sessions.models import Session
from django.db import connection, transaction
from django.test import Client, RequestFactory, override_settings
from django.utils import timezone

from authn.models import (
    ExternalIdentity,
    OIDCSessionGroup,
    SessionBinding,
    SIDRevocationMarker,
)
from authn.services import create_verified_session, revoke_verified_sid

assert connection.vendor == "postgresql"
assert connection.get_autocommit()
assert not connection.in_atomic_block

User = get_user_model()
CLIENT_LAB = "app-lab"
CLIENT_OTHER = "app-other"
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
    "tmp/check_a13a.py",
)
source_hash = hashlib.sha256()
for rel in source_files:
    source_hash.update(rel.encode("utf-8"))
    source_hash.update((project_root / rel).read_bytes())
bundle_sha256 = source_hash.hexdigest()

print(f"Python={sys.version.split()[0]} Django={django.get_version()}")
print(f"Database={connection.vendor}")
print(f"Source bundle SHA256={bundle_sha256}")


def make_request(session_key=None):
    req = RequestFactory().get("/")
    req.session = SessionStore(session_key=session_key)
    req.user = AnonymousUser()
    return req


def check_session(binding, expected_user_id, expected_http):
    backend_user = get_user(make_request(binding.session_key))
    if expected_user_id is None:
        assert not backend_user.is_authenticated
    else:
        assert backend_user.is_authenticated
        assert backend_user.pk == expected_user_id

    with override_settings(
        OIDC_ISSUER=binding.group.issuer,
        OIDC_CLIENT_ID=binding.group.client_id,
        DEBUG=False,
    ):
        browser = Client(HTTP_HOST="app.readiness.test")
        browser.cookies[settings.SESSION_COOKIE_NAME] = binding.session_key
        response = browser.get("/private/", secure=True)

    assert response.status_code == expected_http, (
        f"Expected HTTP {expected_http}, got {response.status_code}"
    )
    if expected_user_id is not None:
        assert response.wsgi_request.user.pk == expected_user_id
        assert "no-store" in response.headers["Cache-Control"]


prefix = f"probe-a13a-{uuid4().hex}"
started_at = timezone.now().isoformat()
print(f"A13a started_at={started_at}")

sid_1 = f"{prefix}-s01"
sid_2 = f"{prefix}-s02"
sid_3 = f"{prefix}-s03"
sub_a_u1 = f"{prefix}-sub-a-u1"
sub_a_u2 = f"{prefix}-sub-a-u2"
sub_b_u2 = f"{prefix}-sub-b-u2"

session_keys = []
bindings = {}

try:
    # Fixture cross_client_sessions: 6 groups (G01..G06), 7 bindings (B01..B07 -> D01..D07)
    with transaction.atomic():
        u1 = User.objects.create_user(username=f"{prefix}-u1", password=None)
        u2 = User.objects.create_user(username=f"{prefix}-u2", password=None)
        ExternalIdentity.objects.create(issuer=ISSUER_A, subject=sub_a_u1, user=u1)
        ExternalIdentity.objects.create(issuer=ISSUER_A, subject=sub_a_u2, user=u2)
        ExternalIdentity.objects.create(issuer=ISSUER_B, subject=sub_b_u2, user=u2)

        specs = [
            ("D01", ISSUER_A, CLIENT_LAB, sid_1, sub_a_u1, u1),    # B01 in G01
            ("D02", ISSUER_A, CLIENT_LAB, sid_1, sub_a_u1, u1),    # B02 in G01
            ("D03", ISSUER_A, CLIENT_LAB, sid_2, sub_a_u1, u1),    # B03 in G02
            ("D04", ISSUER_A, CLIENT_LAB, sid_3, sub_a_u2, u2),    # B04 in G03
            ("D05", ISSUER_B, CLIENT_LAB, sid_1, sub_b_u2, u2),    # B05 in G04
            ("D06", ISSUER_A, CLIENT_OTHER, sid_1, sub_a_u1, u1),  # B06 in G05 (same issuer, user, sid=S01, different client!)
            ("D07", ISSUER_A, CLIENT_OTHER, sid_2, sub_a_u1, u1),  # B07 in G06
        ]
        for ref, issuer, cid, sid, sub, usr in specs:
            with override_settings(OIDC_ISSUER=issuer, OIDC_CLIENT_ID=cid):
                b = create_verified_session(
                    make_request(),
                    issuer=issuer,
                    client_id=cid,
                    sid=sid,
                    subject=sub,
                )
            assert b.user_id == usr.pk
            session_keys.append(b.session_key)
            bindings[ref] = b

    assert not connection.in_atomic_block
    group_ids = {b.group_id for b in bindings.values()}
    assert len(group_ids) == 6
    assert len(set(session_keys)) == 7
    assert bindings["D01"].group_id == bindings["D02"].group_id
    # Confirm G01 and G05 share identical issuer, subject, and sid, differing ONLY in client_id!
    assert bindings["D01"].group.issuer == bindings["D06"].group.issuer == ISSUER_A
    assert bindings["D01"].group.subject == bindings["D06"].group.subject == sub_a_u1
    assert bindings["D01"].group.sid == bindings["D06"].group.sid == sid_1
    assert bindings["D01"].group.client_id == CLIENT_LAB
    assert bindings["D06"].group.client_id == CLIENT_OTHER

    before_http = {}
    for ref, b in bindings.items():
        check_session(b, b.user_id, 200)
        before_http[ref] = 200

    control_refs = ("D03", "D04", "D05", "D06", "D07")
    control_group_ids = [bindings[r].group_id for r in control_refs]
    control_binding_ids = [bindings[r].pk for r in control_refs]
    control_keys = [bindings[r].session_key for r in control_refs]

    def control_snapshot():
        return [
            list(OIDCSessionGroup.objects.filter(pk__in=control_group_ids).order_by("pk").values()),
            list(SessionBinding.objects.filter(pk__in=control_binding_ids).order_by("pk").values()),
            list(Session.objects.filter(session_key__in=control_keys).order_by("session_key").values()),
        ]

    before_controls = control_snapshot()

    # Step 1: REVOKE_VERIFIED_GROUP_AND_COMMIT for (KC-A, app-lab, S01, SUB-A-U1)
    with transaction.atomic():
        rev_result = revoke_verified_sid(
            issuer=ISSUER_A,
            client_id=CLIENT_LAB,
            sid=sid_1,
            subject=sub_a_u1,
        )

    assert not connection.in_atomic_block
    assert rev_result == {
        "marker_created": True,
        "groups_revoked": 1,
        "bindings_revoked": 2,
        "sessions_deleted": 2,
    }

    # Marker exists ONLY for app-lab, NOT for app-other!
    assert SIDRevocationMarker.objects.filter(
        issuer=ISSUER_A,
        client_id=CLIENT_LAB,
        sid=sid_1,
    ).exists()
    assert not SIDRevocationMarker.objects.filter(
        issuer=ISSUER_A,
        client_id=CLIENT_OTHER,
        sid=sid_1,
    ).exists()

    # Step 2 & 3: probe storage and /private/ access after commit
    for ref in ("D01", "D02"):
        b = bindings[ref]
        b.refresh_from_db()
        assert b.revoked_at is not None
        assert not Session.objects.filter(session_key=b.session_key).exists()
        check_session(b, None, 403)

    assert control_snapshot() == before_controls
    for ref in control_refs:
        b = bindings[ref]
        b.refresh_from_db()
        assert b.revoked_at is None
        assert Session.objects.filter(session_key=b.session_key).exists()
        check_session(b, b.user_id, 200)

    print(
        "A13a revoked=[B01,B02] D01,D02=INVALIDATED/403 "
        "D03..D07=AUTHENTICATED/200 (app-other G05/D06 untouched): PASS"
    )
    observed = {
        "before_http": before_http,
        "revocation_result": rev_result,
        "revoked_binding_ids": ["B01", "B02"],
        "active_binding_ids": ["B03", "B04", "B05", "B06", "B07"],
        "app_other_marker_absent": True,
        "django_session_states": {
            "D01": "INVALIDATED",
            "D02": "INVALIDATED",
            "D03": "AUTHENTICATED",
            "D04": "AUTHENTICATED",
            "D05": "AUTHENTICATED",
            "D06": "AUTHENTICATED",
            "D07": "AUTHENTICATED",
        },
        "after_commit_http": {
            "D01": 403,
            "D02": 403,
            "D03": 200,
            "D04": 200,
            "D05": 200,
            "D06": 200,
            "D07": 200,
        },
        "access": {
            "D01": "DENY",
            "D02": "DENY",
            "D03": "ALLOW",
            "D04": "ALLOW",
            "D05": "ALLOW",
            "D06": "ALLOW",
            "D07": "ALLOW",
        },
        "probe_data_cleaned": True,
    }
finally:
    with transaction.atomic():
        Session.objects.filter(session_key__in=session_keys).delete()
        SessionBinding.objects.filter(session_key__in=session_keys).delete()
        OIDCSessionGroup.objects.filter(sid__startswith=prefix).delete()
        SIDRevocationMarker.objects.filter(sid__startswith=prefix).delete()
        User.objects.filter(username__startswith=prefix).delete()
    assert not Session.objects.filter(session_key__in=session_keys).exists()
    assert not SessionBinding.objects.filter(session_key__in=session_keys).exists()
    assert not OIDCSessionGroup.objects.filter(sid__startswith=prefix).exists()
    assert not SIDRevocationMarker.objects.filter(sid__startswith=prefix).exists()
    assert not User.objects.filter(username__startswith=prefix).exists()

payload = {
    "case": "A13a",
    "started_at": started_at,
    "finished_at": timezone.now().isoformat(),
    "python": sys.version.split()[0],
    "django": django.get_version(),
    "database": connection.vendor,
    "source_bundle_sha256": bundle_sha256,
    "status": "PASS",
    "observed": observed,
}
(out_dir / "a13a_results.json").write_text(
    json.dumps(payload, indent=2, ensure_ascii=False),
    encoding="utf-8",
)
print("A13a: ALL CHECKS PASSED; cleanup verified.")
