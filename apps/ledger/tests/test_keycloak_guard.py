"""Offline guard tests for Keycloak Admin Events API client."""
from __future__ import annotations

import unittest
from unittest.mock import Mock

from apps.ledger.keycloak import BASE, CA, LabEventsClient, LedgerAPIError


class KeycloakClientGuardTests(unittest.TestCase):
    def test_client_enforces_lab_ca_no_trust_env_no_redirects_and_path_guard(self):
        client = LabEventsClient()
        try:
            self.assertEqual(client.session.verify, str(CA))
            self.assertFalse(client.session.trust_env)

            for bad_path in ("//evil.example/steal", "http://evil.example/steal", "relative"):
                with self.assertRaises(LedgerAPIError):
                    client.request("GET", bad_path)

            client.session.request = Mock(
                return_value=Mock(status_code=302, text="SECRET_BODY_SHOULD_NOT_LEAK")
            )
            with self.assertRaisesRegex(LedgerAPIError, "HTTP 302") as caught:
                client.request("GET", "/admin/realms/webauthn-lab/events")
            self.assertNotIn("SECRET_BODY_SHOULD_NOT_LEAK", str(caught.exception))

            args, kwargs = client.session.request.call_args
            self.assertEqual(args, ("GET", BASE + "/admin/realms/webauthn-lab/events"))
            self.assertFalse(kwargs["allow_redirects"])
        finally:
            client.close()

    def test_events_paginates_and_username_caches_with_404_fallback(self):
        client = LabEventsClient()
        try:
            page1 = [{"id": "e1"}, {"id": "e2"}]
            page2 = [{"id": "e3"}]
            resp1 = Mock(status_code=200)
            resp1.json.return_value = page1
            resp2 = Mock(status_code=200)
            resp2.json.return_value = page2
            user_ok = Mock(status_code=200)
            user_ok.json.return_value = {"id": "u1", "username": "lab-user-01"}
            user_missing = Mock(status_code=404, text="not found")

            client.session.request = Mock(
                side_effect=[resp1, resp2, user_ok, user_missing]
            )
            events = client.events("2026-11-16", page_size=2)
            self.assertEqual([e["id"] for e in events], ["e1", "e2", "e3"])

            self.assertEqual(client.username("u1"), "lab-user-01")
            # Second lookup hits cache (no extra HTTP call).
            self.assertEqual(client.username("u1"), "lab-user-01")
            self.assertEqual(client.username("deleted-u"), "unknown")
            self.assertEqual(client.session.request.call_count, 4)
        finally:
            client.close()


    def test_authenticate_uses_read_only_service_account_in_lab_realm(self):
        from apps.ledger.keycloak import SERVICE_CLIENT_ID, TOKEN_PATH

        client = LabEventsClient()
        try:
            ok = Mock(status_code=200)
            ok.json.return_value = {"access_token": "tok"}
            client.session.request = Mock(return_value=ok)
            client.authenticate("s3cret")
            args, kwargs = client.session.request.call_args
            self.assertEqual(args, ("POST", BASE + TOKEN_PATH))
            self.assertEqual(TOKEN_PATH, "/realms/webauthn-lab/protocol/openid-connect/token")
            self.assertEqual(kwargs["data"], {"grant_type": "client_credentials"})
            self.assertEqual(kwargs["auth"], (SERVICE_CLIENT_ID, "s3cret"))
            self.assertEqual(client.session.headers["Authorization"], "Bearer tok")

            denied = Mock(status_code=401)
            denied.json.return_value = {"error": "unauthorized_client", "error_description": "SECRET_DETAIL"}
            client.session.request = Mock(return_value=denied)
            with self.assertRaisesRegex(LedgerAPIError, "code=unauthorized_client") as caught:
                client.authenticate("wrong")
            self.assertNotIn("SECRET_DETAIL", str(caught.exception))
            with self.assertRaises(LedgerAPIError):
                client.authenticate("")
        finally:
            client.close()


if __name__ == "__main__":
    unittest.main()
