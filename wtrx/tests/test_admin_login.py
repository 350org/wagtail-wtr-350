"""
Tests that the Wagtail login page is the only place accepting a password, and
that nobody can request or use a password reset link.
"""

from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from allauth.account.utils import user_pk_to_url_str


class TestDjangoAdminLogin(TestCase):
    url = "/django-admin/login/"

    def test_admin_login_url_is_the_replacement(self):
        """Django admin itself sends anonymous users to `admin:login`."""
        self.assertEqual(reverse("admin:login"), self.url)

    def test_anonymous_visitor_is_sent_to_the_wagtail_login(self):
        response = self.client.get(self.url)
        self.assertRedirects(
            response, "/admin/login/?next=/django-admin/", fetch_redirect_response=False
        )

    def test_keeps_the_page_the_visitor_asked_for(self):
        response = self.client.get("/django-admin/auth/user/", follow=True)
        self.assertEqual(
            response.redirect_chain[-1][0], "/admin/login/?next=/django-admin/auth/user/"
        )
        self.assertTemplateNotUsed(response, "admin/login.html")

    def test_posting_valid_credentials_does_not_log_in(self):
        User.objects.create_superuser("admin", "admin@example.com", "password123")
        response = self.client.post(
            self.url, {"username": "admin", "password": "password123"}
        )
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logged_in_superuser_still_reaches_django_admin(self):
        self.client.force_login(
            User.objects.create_superuser("admin", "admin@example.com", "password123")
        )
        response = self.client.get(self.url)
        self.assertRedirects(response, "/django-admin/")

    def test_logged_in_user_without_access_gets_403(self):
        self.client.force_login(User.objects.create_user("editor"))
        self.assertEqual(self.client.get(self.url).status_code, 403)


class TestPasswordResetDisabled(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_superuser(
            "admin", "admin@example.com", "password123"
        )

    def test_reset_forms_are_gone_and_send_no_email(self):
        for url in ("/admin/password_reset/", "/accounts/password/reset/"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
                response = self.client.post(url, {"email": self.user.email})
                self.assertEqual(response.status_code, 404)
        self.assertEqual(mail.outbox, [])

    def test_links_already_sent_no_longer_work(self):
        token = default_token_generator.make_token(self.user)
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        for url in (
            f"/admin/password_reset/confirm/{uid}/{token}/",
            f"/accounts/password/reset/key/{user_pk_to_url_str(self.user)}-{token}/",
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_login_page_does_not_offer_a_reset(self):
        response = self.client.get("/admin/login/")
        self.assertContains(response, 'name="password"')
        self.assertNotContains(response, "password_reset")

    def test_allauth_login_does_not_accept_a_password(self):
        response = self.client.get("/accounts/login/")
        self.assertNotContains(response, 'type="password"')
        self.client.post(
            "/accounts/login/", {"login": "admin", "password": "password123"}
        )
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_google_sign_in_routes_remain(self):
        self.assertEqual(reverse("google_login"), "/accounts/google/login/")
        self.assertEqual(reverse("google_callback"), "/accounts/google/login/callback/")
