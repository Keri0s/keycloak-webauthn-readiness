"""Unit tests for evidence classification (FR-06/FR-07) of stored ledger rows.

Each negative case mirrors a row pattern actually observed in evidence/ledger/so_bang_chung.csv
on 16/11–21/12/2026 that the old outcome column counted as a passkey success/failure.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest

from apps.ledger.cli import main
from apps.ledger.mapping import classify_row, event_to_row
from apps.ledger.schema import EVIDENCE_CLASSES
from apps.ledger.store import save_rows

CRED = "nM5u3QtCpccRf5w7mUkiSThs2BSBfPHxF88P3TG3bO0"


def event(event_type, details=None, error=None, event_id="evt"):
    payload = {"id": event_id, "time": 1797787701445, "type": event_type,
               "realmId": "webauthn-lab", "clientId": "app-lab",
               "userId": "uid-02", "sessionId": "sid-02", "details": details or {}}
    if error:
        payload["error"] = error
    row = event_to_row(payload, pulled_at="2026-12-21T17:35:32.482Z")
    assert row is not None
    return row


class ClassifyRowTests(unittest.TestCase):
    def test_passkey_login_requires_passwordless_credential_and_uv_true(self):
        row = event("LOGIN", {"username": "lab-user-02", "credential_type": "webauthn-passwordless",
                              "public_key_credential_id": CRED,
                              "web_authn_authenticator_user_verification_checked": "true"})
        self.assertEqual(classify_row(row), "passkey_login_success")

    def test_login_ending_password_plus_registration_is_not_passkey_login(self):
        # 17:19:51.346Z / 17:28:17.942Z: credential ID present, UV empty.
        row = event("LOGIN", {"username": "lab-user-02", "credential_type": "webauthn-passwordless",
                              "public_key_credential_id": CRED})
        self.assertEqual(row["outcome"], "success")
        self.assertEqual(classify_row(row), "other_login_success")

    def test_login_with_uv_false_is_not_passkey_login(self):
        row = event("LOGIN", {"credential_type": "webauthn-passwordless", "public_key_credential_id": CRED,
                              "web_authn_authenticator_user_verification_checked": "false"})
        self.assertEqual(classify_row(row), "other_login_success")

    def test_login_without_credential_id_is_not_passkey_login(self):
        # 23/11 02:47:50Z: LOGIN success with no credential fields (SSO reuse or password).
        row = event("LOGIN", {"username": "lab-user-01"})
        self.assertEqual(classify_row(row), "other_login_success")

    def test_legacy_webauthn_2fa_login_is_separated(self):
        # 16–19/11: password + WebAuthn 2FA flow, credential_type=webauthn.
        row = event("LOGIN", {"credential_type": "webauthn", "public_key_credential_id": "RB1PYh3LHn79OqdBGT1tABCzRBfn7XmqOjIuJjugV0w",
                              "web_authn_authenticator_user_verification_checked": "true"})
        self.assertEqual(classify_row(row), "webauthn_2fa_login_success")

    def test_passkey_registration(self):
        row = event("UPDATE_CREDENTIAL", {"credential_type": "webauthn-passwordless", "public_key_credential_id": CRED,
                                          "custom_required_action": "webauthn-register-passwordless"})
        self.assertEqual(classify_row(row), "passkey_registration_success")

    def test_non_passkey_credential_update_is_not_passkey_registration(self):
        row = event("UPDATE_CREDENTIAL", {"credential_type": "password"})
        self.assertEqual(classify_row(row), "other_registration_success")

    def test_webauthn_error_is_fr07_failure(self):
        row = event("LOGIN_ERROR", {"credential_type": "webauthn-passwordless",
                                    "web_authn_authentication_error": "webauthn-error-api-not-allowed"},
                    error="not_allowed")
        self.assertEqual(classify_row(row), "passkey_login_failure")

    def test_oidc_protocol_errors_are_not_fr07_failures(self):
        # Smoke test S11–S14 (missing PKCE, implicit flow, bad redirect, ROPC) and
        # credential setup required for a user without passkey.
        for error in ("invalid_request", "not_allowed", "invalid_redirect_uri",
                      "invalid_client_credentials", "invalid_user_credentials"):
            with self.subTest(error=error):
                self.assertEqual(classify_row(event("LOGIN_ERROR", error=error)), "other_failure")

    def test_every_class_has_a_description(self):
        for row in (event("LOGIN"), event("LOGIN_ERROR"), event("UPDATE_CREDENTIAL"), event("UPDATE_CREDENTIAL_ERROR")):
            self.assertIn(classify_row(row), EVIDENCE_CLASSES)


class CliClassTests(unittest.TestCase):
    def test_show_class_filter_and_summary(self):
        rows = [
            {**event("LOGIN", {"credential_type": "webauthn-passwordless", "public_key_credential_id": CRED,
                                "web_authn_authenticator_user_verification_checked": "true"}), "evidence_id": "evt-pk"},
            {**event("LOGIN", {"credential_type": "webauthn-passwordless", "public_key_credential_id": CRED}),
             "evidence_id": "evt-reg-login"},
            {**event("LOGIN_ERROR", error="invalid_request"), "evidence_id": "evt-oidc"},
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "ledger.csv"
            save_rows(path, rows)
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(["show", "--class", "passkey_login_success", "--ledger", str(path)])
            self.assertEqual(rc, 0)
            self.assertIn("evt-pk", buf.getvalue())
            self.assertNotIn("evt-reg-login", buf.getvalue())
            self.assertNotIn("evt-oidc", buf.getvalue())

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(["summary", "--ledger", str(path)])
            out = buf.getvalue()
            self.assertEqual(rc, 0)
            self.assertRegex(out, r"passkey_login_success\s+1 ")
            self.assertRegex(out, r"other_login_success\s+1 ")
            self.assertRegex(out, r"other_failure\s+1 ")

            buf = io.StringIO()
            with redirect_stdout(buf):
                main(["show", "--id", "evt-reg-login", "--ledger", str(path)])
            self.assertIn("evidence_class: other_login_success", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
