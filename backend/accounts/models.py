import calendar
from datetime import date

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models, transaction
from django.utils import timezone


def add_months(day, months):
    """`day` shifted forward by whole calendar months.

    Written by hand rather than pulled from dateutil: the only rule that
    matters here is that a subscription started on the 31st still ends on the
    last day of a shorter month, and that is one line of calendar.
    """
    index = day.month - 1 + months
    year = day.year + index // 12
    month = index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


class AdminUserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("role", AdminUser.ROLE_SUPERADMIN)
        return self.create_user(email, password, **extra_fields)


class AdminUser(AbstractBaseUser, PermissionsMixin):
    """A studio account.

    Photographers get the same tools as the owner — upload, folders, people,
    settings — but only ever over their own galleries. The scoping lives in
    weddings/permissions.py and is applied by every admin view, so the
    difference between the two roles is *which galleries exist* for them, not
    which buttons they see.
    """

    ROLE_SUPERADMIN = "superadmin"
    ROLE_PHOTOGRAPHER = "photographer"
    ROLE_CHOICES = [
        (ROLE_SUPERADMIN, "Administrator"),
        (ROLE_PHOTOGRAPHER, "Fotograf"),
    ]

    # How a photographer is paying, as seen by the rest of the app. Derived
    # from the two fields below rather than stored: a flag saying "this one is
    # on a subscription" would go stale the day the subscription lapses.
    BILLING_SUPERADMIN = "superadmin"
    BILLING_SUBSCRIPTION = "subscription"
    BILLING_PER_WEDDING = "per_wedding"
    BILLING_UNPAID = "unpaid"

    THEME_LIGHT = "light"
    THEME_DARK = "dark"
    THEME_CHOICES = [
        (THEME_LIGHT, "Deschisă"),
        (THEME_DARK, "Închisă"),
    ]

    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=150, blank=True)
    role = models.CharField(max_length=12, choices=ROLE_CHOICES, default=ROLE_PHOTOGRAPHER)
    is_staff = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    date_joined = models.DateTimeField(auto_now_add=True)

    # --- Access to creating galleries ---------------------------------
    # Two ways of paying, both granted by hand by the administrator after the
    # money actually arrives — there is no payment provider in the loop, so
    # the only state worth keeping is what the photographer is still owed.
    #
    #   per gallery  -> `wedding_credits`, one spent for each gallery created
    #   subscription -> `subscription_until`, unlimited galleries until then
    #
    # They are not exclusive: a photographer can hold leftover credits while
    # on a subscription, and fall back on them when it lapses.
    wedding_credits = models.PositiveIntegerField(
        default=0, help_text="Galerii pe care contul le mai poate crea (plată per nuntă)."
    )
    subscription_until = models.DateField(
        null=True, blank=True, help_text="Ultima zi de abonament. Gol = fără abonament."
    )

    # Panel appearance. Kept on the account rather than in the browser so it
    # follows the photographer to the laptop they edit on tonight, and so a
    # shared machine doesn't hand one person's choice to the next. Light is the
    # default: the panel is designed on paper, dark is the deliberate opt-in.
    theme = models.CharField(max_length=5, choices=THEME_CHOICES, default=THEME_LIGHT)

    objects = AdminUserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        ordering = ["full_name", "email"]

    def __str__(self):
        return self.full_name or self.email

    @property
    def is_superadmin(self):
        return self.role == self.ROLE_SUPERADMIN

    @property
    def display_name(self):
        return self.full_name or self.email

    # --- Billing ------------------------------------------------------

    @property
    def subscription_active(self):
        return (
            self.subscription_until is not None
            and timezone.localdate() <= self.subscription_until
        )

    @property
    def billing_status(self):
        if self.is_superadmin:
            return self.BILLING_SUPERADMIN
        if self.subscription_active:
            return self.BILLING_SUBSCRIPTION
        if self.wedding_credits > 0:
            return self.BILLING_PER_WEDDING
        return self.BILLING_UNPAID

    @property
    def can_create_wedding(self):
        return self.billing_status != self.BILLING_UNPAID

    def consume_wedding_credit(self):
        """Spend one gallery from this account's allowance.

        Returns True when the gallery may be created. A subscription covers
        any number of galleries, so nothing is spent while it runs; only the
        per-gallery credits are counted down.

        The check and the decrement happen under a row lock so two galleries
        created at the same instant can't both spend the same last credit.
        Deleting a gallery does not hand the credit back — the photographer
        paid for the upload, not for the row.
        """
        if self.is_superadmin:
            return True

        with transaction.atomic():
            fresh = AdminUser.objects.select_for_update().get(pk=self.pk)
            if fresh.subscription_active:
                return True
            if fresh.wedding_credits < 1:
                return False
            fresh.wedding_credits -= 1
            fresh.save(update_fields=["wedding_credits"])

        self.wedding_credits = fresh.wedding_credits
        return True

    def extend_subscription(self, months):
        """Push the subscription `months` further out.

        Counted from today when the account has no live subscription, and from
        the current end date when it does — so renewing early doesn't throw
        away the days still left.
        """
        today = timezone.localdate()
        base = self.subscription_until if self.subscription_active else today
        self.subscription_until = add_months(base, months)
        return self.subscription_until
