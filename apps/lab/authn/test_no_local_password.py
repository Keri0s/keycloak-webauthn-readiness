"""Offline routing tests: the lab app exposes no local password login (D07)."""
from django.test import SimpleTestCase
from django.urls import Resolver404, resolve


class NoLocalPasswordRouteTests(SimpleTestCase):
    def test_django_admin_is_not_routed(self):
        for path in ("/admin/", "/admin/login/"):
            with self.subTest(path=path), self.assertRaises(Resolver404):
                resolve(path)

    def test_login_entry_point_is_oidc(self):
        self.assertEqual(resolve("/auth/login/").url_name, "oidc_login")
