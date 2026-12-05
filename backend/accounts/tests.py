from datetime import date, timedelta

from django.test import TestCase
from django.utils import timezone

from weddings.models import Wedding

from .models import AdminUser, add_months

STRONG = "a-strong-password-123"


class PhotographerAccountApiTests(TestCase):
    def setUp(self):
        self.owner = AdminUser.objects.create_superuser(email="owner@example.com", password=STRONG)
        self.alice = AdminUser.objects.create_user(
            email="alice@example.com", password=STRONG, role=AdminUser.ROLE_PHOTOGRAPHER
        )

    def test_owner_can_create_a_photographer(self):
        self.client.force_login(self.owner)
        res = self.client.post(
            "/api/auth/photographers/",
            {"email": "nou@example.com", "full_name": "Nou Fotograf", "password": STRONG},
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 201, res.content)
        created = AdminUser.objects.get(email="nou@example.com")
        self.assertEqual(created.role, AdminUser.ROLE_PHOTOGRAPHER)
        self.assertTrue(created.check_password(STRONG))

    def test_created_photographer_can_log_in(self):
        self.client.force_login(self.owner)
        self.client.post(
            "/api/auth/photographers/",
            {"email": "nou@example.com", "password": STRONG},
            content_type="application/json",
        )
        self.client.logout()

        res = self.client.post(
            "/api/auth/login/",
            {"email": "nou@example.com", "password": STRONG},
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.json()["role"], AdminUser.ROLE_PHOTOGRAPHER)

    def test_duplicate_email_is_rejected(self):
        self.client.force_login(self.owner)
        res = self.client.post(
            "/api/auth/photographers/",
            {"email": "alice@example.com", "password": STRONG},
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 400)

    def test_short_password_is_accepted(self):
        """No strength rules by design — the owner sets these by hand."""
        self.client.force_login(self.owner)
        res = self.client.post(
            "/api/auth/photographers/",
            {"email": "nou@example.com", "password": "1234"},
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 201, res.content)
        self.assertTrue(AdminUser.objects.get(email="nou@example.com").check_password("1234"))

    def test_empty_password_is_rejected(self):
        self.client.force_login(self.owner)
        res = self.client.post(
            "/api/auth/photographers/",
            {"email": "nou@example.com", "password": ""},
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 400)

    def test_absurdly_long_password_is_rejected(self):
        self.client.force_login(self.owner)
        res = self.client.post(
            "/api/auth/photographers/",
            {"email": "nou@example.com", "password": "x" * 200},
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 400)

    def test_owner_can_delete_a_photographer_and_galleries_survive(self):
        wedding = Wedding.objects.create(title="N", photographer_name="A", owner=self.alice)
        self.client.force_login(self.owner)

        res = self.client.delete(f"/api/auth/photographers/{self.alice.id}/")
        self.assertEqual(res.status_code, 204)
        self.assertFalse(AdminUser.objects.filter(id=self.alice.id).exists())

        wedding.refresh_from_db()
        self.assertIsNone(wedding.owner_id)

    def test_owner_cannot_delete_themselves(self):
        self.client.force_login(self.owner)
        res = self.client.delete(f"/api/auth/photographers/{self.owner.id}/")
        self.assertEqual(res.status_code, 400)
        self.assertTrue(AdminUser.objects.filter(id=self.owner.id).exists())

    def test_photographer_cannot_manage_accounts(self):
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get("/api/auth/photographers/").status_code, 403)
        self.assertEqual(
            self.client.post(
                "/api/auth/photographers/",
                {"email": "x@example.com", "password": STRONG},
                content_type="application/json",
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.delete(f"/api/auth/photographers/{self.owner.id}/").status_code, 403
        )


class PasswordChangeTests(TestCase):
    def setUp(self):
        self.user = AdminUser.objects.create_user(
            email="alice@example.com", password=STRONG, role=AdminUser.ROLE_PHOTOGRAPHER
        )
        self.client.force_login(self.user)

    def test_user_can_change_their_own_password(self):
        res = self.client.post(
            "/api/auth/password/",
            {"current_password": STRONG, "new_password": "another-strong-pass-99"},
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 200, res.content)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("another-strong-pass-99"))

    def test_stays_logged_in_after_changing_password(self):
        self.client.post(
            "/api/auth/password/",
            {"current_password": STRONG, "new_password": "another-strong-pass-99"},
            content_type="application/json",
        )
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)

    def test_wrong_current_password_is_rejected(self):
        res = self.client.post(
            "/api/auth/password/",
            {"current_password": "gresita", "new_password": "another-strong-pass-99"},
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(STRONG))

    def test_short_new_password_is_accepted(self):
        res = self.client.post(
            "/api/auth/password/",
            {"current_password": STRONG, "new_password": "1234"},
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 200, res.content)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("1234"))

    def test_empty_new_password_is_rejected(self):
        res = self.client.post(
            "/api/auth/password/",
            {"current_password": STRONG, "new_password": ""},
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(STRONG))


class AddMonthsTests(TestCase):
    def test_keeps_the_day_of_month(self):
        self.assertEqual(add_months(date(2026, 1, 15), 1), date(2026, 2, 15))

    def test_clamps_to_the_last_day_of_a_shorter_month(self):
        self.assertEqual(add_months(date(2026, 1, 31), 1), date(2026, 2, 28))

    def test_crosses_the_year(self):
        self.assertEqual(add_months(date(2026, 8, 27), 12), date(2027, 8, 27))
        self.assertEqual(add_months(date(2026, 11, 3), 3), date(2027, 2, 3))


class WeddingAllowanceTests(TestCase):
    """Creating a gallery is the paid action: either a live subscription
    covers it, or one per-gallery credit is spent on it."""

    def setUp(self):
        self.owner = AdminUser.objects.create_superuser(email="owner@example.com", password=STRONG)
        self.alice = AdminUser.objects.create_user(
            email="alice@example.com", password=STRONG, role=AdminUser.ROLE_PHOTOGRAPHER
        )

    def _create_wedding(self):
        return self.client.post(
            "/api/admin/weddings/",
            {"title": "Nunta", "photographer_name": "Alice"},
            content_type="application/json",
        )

    def test_unpaid_photographer_is_refused_with_402(self):
        self.client.force_login(self.alice)
        res = self._create_wedding()
        self.assertEqual(res.status_code, 402, res.content)
        self.assertEqual(res.json()["code"], "payment_required")
        self.assertFalse(res.json()["billing"]["can_create_wedding"])
        self.assertFalse(Wedding.objects.exists())

    def test_a_credit_pays_for_one_gallery(self):
        self.alice.wedding_credits = 1
        self.alice.save(update_fields=["wedding_credits"])
        self.client.force_login(self.alice)

        self.assertEqual(self._create_wedding().status_code, 201)
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.wedding_credits, 0)

        # ...and the next one is refused, because that credit is spent.
        self.assertEqual(self._create_wedding().status_code, 402)
        self.assertEqual(Wedding.objects.count(), 1)

    def test_subscription_covers_any_number_of_galleries(self):
        self.alice.subscription_until = timezone.localdate() + timedelta(days=30)
        self.alice.save(update_fields=["subscription_until"])
        self.client.force_login(self.alice)

        for _ in range(3):
            self.assertEqual(self._create_wedding().status_code, 201)
        self.assertEqual(Wedding.objects.count(), 3)

        self.alice.refresh_from_db()
        self.assertEqual(self.alice.wedding_credits, 0)  # nothing was spent

    def test_subscription_ending_today_still_counts(self):
        self.alice.subscription_until = timezone.localdate()
        self.alice.save(update_fields=["subscription_until"])
        self.client.force_login(self.alice)
        self.assertEqual(self._create_wedding().status_code, 201)

    def test_expired_subscription_falls_back_to_credits(self):
        self.alice.subscription_until = timezone.localdate() - timedelta(days=1)
        self.alice.wedding_credits = 1
        self.alice.save(update_fields=["subscription_until", "wedding_credits"])
        self.client.force_login(self.alice)

        self.assertEqual(self._create_wedding().status_code, 201)
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.wedding_credits, 0)
        self.assertEqual(self._create_wedding().status_code, 402)

    def test_administrator_never_needs_an_allowance(self):
        self.client.force_login(self.owner)
        self.assertEqual(self._create_wedding().status_code, 201)
        self.owner.refresh_from_db()
        self.assertEqual(self.owner.wedding_credits, 0)

    def test_unpaid_photographer_can_still_edit_existing_galleries(self):
        """Running out only stops new galleries — the ones already delivered
        stay editable, otherwise a lapsed subscription would strand a couple's
        photos halfway through delivery."""
        wedding = Wedding.objects.create(title="N", photographer_name="A", owner=self.alice)
        self.client.force_login(self.alice)
        res = self.client.patch(
            f"/api/admin/weddings/{wedding.id}/",
            {"title": "Titlu nou"},
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 200, res.content)

    def test_billing_state_is_reported_on_me(self):
        self.client.force_login(self.alice)
        billing = self.client.get("/api/auth/me/").json()["billing"]
        self.assertEqual(billing["status"], "unpaid")
        self.assertFalse(billing["can_create_wedding"])

        self.alice.wedding_credits = 2
        self.alice.save(update_fields=["wedding_credits"])
        billing = self.client.get("/api/auth/me/").json()["billing"]
        self.assertEqual(billing["status"], "per_wedding")
        self.assertEqual(billing["wedding_credits"], 2)
        self.assertTrue(billing["can_create_wedding"])


class BillingGrantApiTests(TestCase):
    """The administrator's controls over one photographer's access."""

    def setUp(self):
        self.owner = AdminUser.objects.create_superuser(email="owner@example.com", password=STRONG)
        self.alice = AdminUser.objects.create_user(
            email="alice@example.com", password=STRONG, role=AdminUser.ROLE_PHOTOGRAPHER
        )
        self.url = f"/api/auth/photographers/{self.alice.id}/billing/"

    def _post(self, body):
        return self.client.post(self.url, body, content_type="application/json")

    def test_owner_can_add_credits(self):
        self.client.force_login(self.owner)
        res = self._post({"add_credits": 3})
        self.assertEqual(res.status_code, 200, res.content)
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.wedding_credits, 3)
        self.assertEqual(res.json()["billing"]["status"], "per_wedding")

    def test_owner_can_set_an_exact_number_of_credits(self):
        self.alice.wedding_credits = 7
        self.alice.save(update_fields=["wedding_credits"])
        self.client.force_login(self.owner)

        self._post({"wedding_credits": 2})
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.wedding_credits, 2)

    def test_removing_more_credits_than_available_stops_at_zero(self):
        self.client.force_login(self.owner)
        self._post({"add_credits": -5})
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.wedding_credits, 0)

    def test_adding_a_subscription_starts_from_today(self):
        self.client.force_login(self.owner)
        res = self._post({"add_months": 12})
        self.assertEqual(res.status_code, 200, res.content)
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.subscription_until, add_months(timezone.localdate(), 12))
        self.assertEqual(res.json()["billing"]["status"], "subscription")

    def test_renewing_early_extends_the_days_still_left(self):
        current = timezone.localdate() + timedelta(days=40)
        self.alice.subscription_until = current
        self.alice.save(update_fields=["subscription_until"])
        self.client.force_login(self.owner)

        self._post({"add_months": 6})
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.subscription_until, add_months(current, 6))

    def test_renewing_a_lapsed_subscription_starts_over_from_today(self):
        self.alice.subscription_until = timezone.localdate() - timedelta(days=100)
        self.alice.save(update_fields=["subscription_until"])
        self.client.force_login(self.owner)

        self._post({"add_months": 1})
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.subscription_until, add_months(timezone.localdate(), 1))

    def test_owner_can_set_or_clear_the_end_date(self):
        chosen = timezone.localdate() + timedelta(days=200)
        self.client.force_login(self.owner)

        self._post({"subscription_until": str(chosen)})
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.subscription_until, chosen)

        self._post({"subscription_until": None})
        self.alice.refresh_from_db()
        self.assertIsNone(self.alice.subscription_until)

    def test_empty_body_is_rejected(self):
        self.client.force_login(self.owner)
        self.assertEqual(self._post({}).status_code, 400)

    def test_photographer_cannot_grant_themselves_anything(self):
        self.client.force_login(self.alice)
        res = self._post({"add_credits": 100})
        self.assertEqual(res.status_code, 403)
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.wedding_credits, 0)

    def test_unknown_account_is_404(self):
        self.client.force_login(self.owner)
        res = self.client.post(
            "/api/auth/photographers/999999/billing/",
            {"add_credits": 1},
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 404)


class ThemeTests(TestCase):
    """The panel's light/dark setting lives on the account, so it follows the
    photographer between browsers instead of being stranded in one."""

    def setUp(self):
        self.owner = AdminUser.objects.create_superuser(email="owner@example.com", password=STRONG)
        self.alice = AdminUser.objects.create_user(
            email="alice@example.com", password=STRONG, role=AdminUser.ROLE_PHOTOGRAPHER
        )

    def test_accounts_start_on_the_light_theme(self):
        self.assertEqual(self.alice.theme, AdminUser.THEME_LIGHT)
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get("/api/auth/me/").json()["theme"], "light")

    def test_photographer_can_save_their_own_theme(self):
        self.client.force_login(self.alice)
        res = self.client.post(
            "/api/auth/theme/", {"theme": "dark"}, content_type="application/json"
        )
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.json()["theme"], "dark")
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.theme, AdminUser.THEME_DARK)

    def test_saved_theme_survives_a_new_session(self):
        self.client.force_login(self.alice)
        self.client.post("/api/auth/theme/", {"theme": "dark"}, content_type="application/json")
        self.client.logout()

        self.client.force_login(self.alice)
        self.assertEqual(self.client.get("/api/auth/me/").json()["theme"], "dark")

    def test_theme_is_per_account(self):
        self.client.force_login(self.alice)
        self.client.post("/api/auth/theme/", {"theme": "dark"}, content_type="application/json")
        self.client.logout()

        self.client.force_login(self.owner)
        self.assertEqual(self.client.get("/api/auth/me/").json()["theme"], "light")

    def test_unknown_theme_is_rejected(self):
        self.client.force_login(self.alice)
        res = self.client.post(
            "/api/auth/theme/", {"theme": "sepia"}, content_type="application/json"
        )
        self.assertEqual(res.status_code, 400)
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.theme, AdminUser.THEME_LIGHT)

    def test_anonymous_cannot_set_a_theme(self):
        res = self.client.post(
            "/api/auth/theme/", {"theme": "dark"}, content_type="application/json"
        )
        self.assertEqual(res.status_code, 403)

    def test_administrator_cannot_repaint_someone_elses_panel(self):
        """`theme` is read-only on the account serializer — it's a preference,
        not something the owner administers."""
        self.client.force_login(self.owner)
        res = self.client.patch(
            f"/api/auth/photographers/{self.alice.id}/",
            {"theme": "dark"},
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 200, res.content)
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.theme, AdminUser.THEME_LIGHT)
