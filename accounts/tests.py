from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

PASSWORD = "Sturdy-Pass-2026"


class SignupTests(TestCase):
    def test_signup_creates_user_logs_in_and_hashes_password(self):
        resp = self.client.post(
            reverse("signup"),
            {"username": "amina", "password1": PASSWORD, "password2": PASSWORD},
        )
        self.assertRedirects(resp, reverse("todos:index"))
        user = User.objects.get(username="amina")
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.password.startswith("argon2"))
        # Logged in straight away
        self.assertEqual(self.client.get(reverse("todos:index")).status_code, 200)

    def test_signup_rejects_duplicate_username_case_insensitively(self):
        User.objects.create_user("amina", password=PASSWORD)
        resp = self.client.post(
            reverse("signup"),
            {"username": "Amina", "password1": PASSWORD, "password2": PASSWORD},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "already exists")
        self.assertEqual(User.objects.count(), 1)

    def test_signup_shows_errors_for_empty_fields(self):
        resp = self.client.post(reverse("signup"), {"username": "", "password1": "", "password2": ""})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "This field is required.", count=3)

    def test_signup_rejects_weak_and_mismatched_passwords(self):
        resp = self.client.post(
            reverse("signup"), {"username": "bob", "password1": "password", "password2": "password"}
        )
        self.assertContains(resp, "too common")
        resp = self.client.post(
            reverse("signup"), {"username": "bob", "password1": PASSWORD, "password2": PASSWORD + "x"}
        )
        self.assertContains(resp, "didn’t match")
        self.assertFalse(User.objects.filter(username="bob").exists())


class LoginLogoutTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("amina", password=PASSWORD)

    def test_login_success_and_session_persists(self):
        resp = self.client.post(reverse("login"), {"username": "amina", "password": PASSWORD})
        self.assertRedirects(resp, reverse("todos:index"))
        # A second, separate request (a page refresh) is still logged in.
        self.assertContains(self.client.get(reverse("todos:index")), "Signed in as")

    def test_session_cookie_is_httponly_and_long_lived(self):
        self.client.post(reverse("login"), {"username": "amina", "password": PASSWORD})
        cookie = self.client.cookies["sessionid"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertTrue(cookie["max-age"])

    def test_wrong_password_shows_clear_error(self):
        resp = self.client.post(reverse("login"), {"username": "amina", "password": "nope"})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "don&#x27;t match an account")

    def test_unknown_user_gets_same_error(self):
        resp = self.client.post(reverse("login"), {"username": "ghost", "password": "nope"})
        self.assertContains(resp, "don&#x27;t match an account")

    def test_empty_fields_show_errors(self):
        resp = self.client.post(reverse("login"), {"username": "", "password": ""})
        self.assertContains(resp, "This field is required.", count=2)

    def test_logout_requires_post_and_ends_session(self):
        self.client.login(username="amina", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        resp = self.client.post(reverse("logout"))
        self.assertRedirects(resp, reverse("login"))
        resp = self.client.get(reverse("todos:index"))
        self.assertRedirects(resp, reverse("login") + "?next=/")

    def test_session_id_rotates_on_login(self):
        self.client.get(reverse("login"))
        session = self.client.session
        session["probe"] = 1
        session.save()
        before = self.client.cookies["sessionid"].value
        self.client.post(reverse("login"), {"username": "amina", "password": PASSWORD})
        self.assertNotEqual(before, self.client.cookies["sessionid"].value)


@override_settings(LOGIN_MAX_FAILURES=3, LOGIN_LOCKOUT_SECONDS=60)
class LoginThrottleTests(TestCase):
    def setUp(self):
        cache.clear()
        User.objects.create_user("amina", password=PASSWORD)

    def test_account_locks_after_repeated_failures(self):
        for _ in range(3):
            self.client.post(reverse("login"), {"username": "amina", "password": "bad"})
        resp = self.client.post(reverse("login"), {"username": "amina", "password": PASSWORD})
        self.assertEqual(resp.status_code, 429)
        self.assertContains(resp, "Too many failed attempts", status_code=429)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_success_resets_failure_count(self):
        for _ in range(2):
            self.client.post(reverse("login"), {"username": "amina", "password": "bad"})
        self.client.post(reverse("login"), {"username": "amina", "password": PASSWORD})
        self.client.post(reverse("logout"))
        for _ in range(2):
            self.client.post(reverse("login"), {"username": "Amina", "password": "bad"})
        resp = self.client.post(reverse("login"), {"username": "amina", "password": PASSWORD})
        self.assertRedirects(resp, reverse("todos:index"))
