from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User

PW = "Str0ng-Passw0rd!"


class AccessTests(TestCase):
    def make(self, role, **kw):
        return User.objects.create_user(username=role, email=f"{role}@x.org", password=PW, role=role, **kw)

    def test_register_donor_is_verified_and_logged_in(self):
        r = self.client.post(reverse("accounts:register"), dict(
            username="d1", first_name="A", last_name="B", email="d1@x.org", phone="1", role="donor",
            password1=PW, password2=PW))
        self.assertRedirects(r, reverse("accounts:dashboard"), fetch_redirect_response=False)
        donor = User.objects.get(username="d1")
        self.assertTrue(donor.is_verified)
        self.assertTrue(hasattr(donor, "donor_profile"))

    def test_django_superuser_receives_system_admin_role(self):
        user = User.objects.create_superuser(username="root", email="root@x.org", password=PW)
        self.assertEqual(user.role, User.Role.ADMIN)
        self.assertTrue(user.is_verified)
        self.client.login(username="root", password=PW)
        self.assertEqual(self.client.get(reverse("accounts:admin")).status_code, 200)

    def test_logout_requires_post_and_ends_session(self):
        self.make("donor")
        self.client.login(username="donor", password=PW)
        self.client.post(reverse("accounts:logout"))
        self.assertEqual(self.client.get(reverse("accounts:donor")).status_code, 302)

    def test_hospital_needs_verification_and_cannot_self_register_as_admin(self):
        base = dict(username="h1", email="h1@x.org", password1=PW, password2=PW, organisation="City Hospital")
        self.client.post(reverse("accounts:register"), {**base, "role": "hospital"})
        self.assertFalse(User.objects.get(username="h1").is_verified)
        r = self.client.post(reverse("accounts:register"), {**base, "username": "h2", "email": "h2@x.org", "role": "admin"})
        self.assertFalse(User.objects.filter(username="h2").exists())

    def test_role_isolation(self):
        self.make("donor")
        self.client.login(username="donor", password=PW)
        self.assertEqual(self.client.get(reverse("accounts:donor")).status_code, 200)
        for name in ("hospital", "blood_bank", "admin", "verify"):
            self.assertEqual(self.client.get(reverse(f"accounts:{name}")).status_code, 403)

    def test_anonymous_redirected_to_login(self):
        self.assertEqual(self.client.get(reverse("accounts:donor")).status_code, 302)

    def test_admin_can_approve_institution(self):
        self.make("admin")
        h = self.make("hospital")
        self.client.login(username="admin", password=PW)
        self.client.post(reverse("accounts:verify_action", args=[h.pk]), {"action": "approve"})
        h.refresh_from_db()
        self.assertTrue(h.is_verified)
