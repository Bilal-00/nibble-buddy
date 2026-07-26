



# Create your models here.

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.timezone import now
from datetime import timedelta
import random
from django.utils import timezone
from django.core.exceptions import ValidationError
from datetime import date
from django.utils.timezone import localdate

class CustomUser(AbstractUser):
    username = None  # Remove username, using email as the primary identifier
    email = models.EmailField(unique=True)
    phone_number = models.CharField(max_length=15, unique=False, null=True, blank=True)
    password = models.CharField(max_length=128)  # Django hashes passwords internally
    full_name = models.CharField(max_length=100, null=True, blank=True)
    
    # New PIN field with default value
    pin = models.CharField(max_length=4, null=True, blank=True)
    # Child user flag
    is_child_user = models.BooleanField(default=False)   # NEW FIELD
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="child_users"
    )

    # Account Security & Verification
    is_verified = models.BooleanField(default=False)
    otp = models.CharField(max_length=6, null=True, blank=True)
    otp_created_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_superuser = models.BooleanField(default=False)

    # Fields for Forgot Password OTP
    reset_otp = models.CharField(max_length=6, null=True, blank=True)
    reset_otp_created_at = models.DateTimeField(null=True, blank=True)
    
    start_free_trial_date = models.DateField(null=True, blank=True)
    start_free_trial_time = models.TimeField(null=True, blank=True)
    # start_free_trial = models.DateTimeField(null=True, blank=True)
    
    # package_name = models.CharField(max_length=50, null=True, blank=True)
    # remaining_add_devices = models.IntegerField(default=0)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Use email instead of username for authentication
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']

    def generate_otp(self):
        """Generate a 4-digit OTP and set its expiration."""
        self.otp = str(random.randint(1000, 9999))
        self.otp_created_at = now()
        self.save()
        return self.otp

    def is_otp_valid(self):
        """Check if OTP is valid (not expired within 30 minutes)."""
        if self.otp and self.otp_created_at:
            return now() - self.otp_created_at <= timedelta(minutes=30)
        return False
    
    def generate_reset_otp(self):
        """Generate OTP for password reset and set expiration time."""
        self.reset_otp = str(random.randint(1000, 9999))
        self.reset_otp_created_at = now()
        self.save()
        return self.reset_otp

    def is_reset_otp_valid(self):
        """Check if reset OTP is valid (not expired within 15 minutes)."""
        if self.reset_otp and self.reset_otp_created_at:
            return now() - self.reset_otp_created_at <= timedelta(minutes=15)
        return False

    def __str__(self):
        return self.email
    
    
    
    
    
    
    
class ContactUs(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name="contact_messages")
    name = models.CharField(max_length=100)
    email = models.EmailField()
    phone_number = models.CharField(max_length=20, null=True, blank=True)
    subject = models.CharField(max_length=200)
    message = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} - {self.subject}"
    
    
    
    
class SessionReport(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="session_reports")
    date = models.DateField()
    time = models.TimeField()
    total_session_time = models.CharField(max_length=50)
    active_eating_time = models.CharField(max_length=50)
    idle_time = models.CharField(max_length=50)   
    number_of_pausing = models.IntegerField()

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Session on {self.date} at {self.time} - {self.total_session_time}"
    
    
    
    

class AddNewDevice(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="devices")
    first_name = models.CharField(max_length=50)
    last_name = models.CharField(max_length=50)
    email = models.EmailField()
    password = models.CharField(max_length=128)  # Will store hashed password

    created_at = models.DateTimeField(auto_now_add=True)
    
    
    def save(self, *args, **kwargs):
        if self._state.adding:  # only run when creating a new record
            now = timezone.now()

            # ✅ Look for an active Family subscription in Subscription table
            subscription = (
                Subscription.objects.filter(
                    user=self.user,
                    is_active=True,
                    product_name__in=["Family Monthly", "Family Yearly"],
                )
                .order_by("-created_at")
                .first()
            )

            if not subscription:
                raise ValidationError("User does not have an active Family subscription.")

            # ✅ Check if user still has device slots left
            if subscription.remaining_add_devices is not None and subscription.remaining_add_devices <= 0:
                raise ValidationError("No remaining device slots available for this subscription.")

            # ✅ Decrease available device count
            if subscription.remaining_add_devices is not None:
                subscription.remaining_add_devices -= 1
                subscription.save(update_fields=["remaining_add_devices"])

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.first_name} {self.last_name} - {self.user.email}"

    
    
    
    
class MonitoringSetting(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="monitoring_setting")
    default_setting = models.CharField(max_length=50)
    video_pause_setting = models.CharField(max_length=50)
    hand_to_mouth_setting = models.CharField(max_length=50)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Monitoring Setting - {self.user.email}"
    
    
    
    
class FreeTrial(models.Model):
    STATUS_CHOICES = [
        ("Active", "Active"),
        ("Expired", "Expired"),
        ("Cancelled", "Cancelled"),
    ]
    
    SUBSCRIPTION_CHOICES = [
        ("true", "True"),
        ("false", "False"),
        ("used", "Used"),
    ]
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name="free_trial")
    start_free_trial_date = models.DateField(null=True, blank=True)
    free_trial_subscription = models.CharField(
        max_length=10,
        choices=SUBSCRIPTION_CHOICES,
        default="false",
    )
    remaining_add_devices = models.IntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Active")

    # Trial settings
    trial_days = models.IntegerField(default=10)  # total trial days
    sessions_per_day = models.IntegerField(default=4)  # allowed sessions per day

    # Daily session tracking
    today_sessions_remaining = models.IntegerField(default=4)  
    today_last_session_time = models.DateTimeField(null=True, blank=True)
    today_next_session_time = models.DateTimeField(null=True, blank=True)
    package_price = models.CharField(max_length=200, null=True,blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # ✅ SAFE END DATE
    @property
    def end_free_trial_date(self):
        """Return end date safely, or None."""
        if not self.start_free_trial_date:
            return None
        return self.start_free_trial_date + timedelta(days=self.trial_days)

    # ✅ SAFE DAYS REMAINING (no crash)
    @property
    def days_remaining(self):
        """Return remaining days safely (0 if missing or expired)."""
        if not self.start_free_trial_date:
            return 0

        end_date = self.end_free_trial_date
        if not end_date:
            return 0

        today = timezone.now().date()
        remaining = (end_date - today).days

        return remaining if remaining > 0 else 0

    def can_start_session(self):
        """
        Check if the user can start a session.
        Safe from None date errors.
        """
        now = timezone.now()
        today = now.date()

        # ✅ If trial never started
        if not self.start_free_trial_date:
            return False, "Free trial not started."

        # ✅ If end date is missing
        if not self.end_free_trial_date:
            return False, "Free trial not active."

        # ✅ Expired trial?
        if today > self.end_free_trial_date:
            return False, "Free trial expired."

        # ✅ Reset daily sessions on new day
        if self.today_last_session_time and self.today_last_session_time.date() != today:
            self.today_sessions_remaining = self.sessions_per_day
            self.today_last_session_time = None
            self.today_next_session_time = None
            self.save(update_fields=[
                "today_sessions_remaining",
                "today_last_session_time",
                "today_next_session_time"
            ])

        # ✅ No sessions left today
        if self.today_sessions_remaining <= 0:
            return False, "No sessions left for today."

        # ✅ Cooldown check
        if self.today_next_session_time and now < self.today_next_session_time:
            remaining_seconds = (self.today_next_session_time - now).total_seconds()
            wait_minutes = max(1, int(remaining_seconds // 60))
            return False, f"Please wait {wait_minutes} minute{'s' if wait_minutes > 1 else ''}."

        return True, "You can start a session."

    def start_session(self):
        """Safe session start."""
        now = timezone.now()
        can_start, message = self.can_start_session()
        if not can_start:
            return False, message

        self.today_sessions_remaining -= 1
        self.today_last_session_time = now
        self.today_next_session_time = now + timedelta(hours=1)
        # self.today_next_session_time = now + timedelta(minutes=1)

        self.save(update_fields=[
            "today_sessions_remaining",
            "today_last_session_time",
            "today_next_session_time"
        ])

        return True, "Session started successfully."

    def __str__(self):
        return f"Free Trial - {self.user.email} ({self.start_free_trial_date})"

    # @property
    # def end_free_trial_date(self):
    #     """Trial expiry date"""
    #     return self.start_free_trial_date + timedelta(days=self.trial_days)

    # @property
    # def days_remaining(self):
    #     """Days left until free trial ends"""
    #     today = timezone.now().date()
    #     remaining = (self.end_free_trial_date - today).days
    #     return remaining if remaining > 0 else 0

    # def can_start_session(self):
    #     """
    #     Check if the user can start a session.
    #     """
    #     now = timezone.now()
    #     today = now.date()

    #     # Expired trial?
    #     if today > self.end_free_trial_date:
    #         return False, "Free trial expired."

    #     # Reset sessions if it's a new day
    #     if self.today_last_session_time and self.today_last_session_time.date() != today:
    #         self.today_sessions_remaining = self.sessions_per_day
    #         self.today_last_session_time = None
    #         self.today_next_session_time = None
    #         self.save()

    #     # Check if any sessions left today
    #     if self.today_sessions_remaining <= 0:
    #         return False, "No sessions left for today."

    #     # Check 1-hour cooldown
    #     if self.today_next_session_time and now < self.today_next_session_time:
    #         remaining_seconds = (self.today_next_session_time - now).total_seconds()
    #         wait_minutes = max(1, int(remaining_seconds // 60))
    #         return False, f"Please wait {wait_minutes} minute{'s' if wait_minutes > 1 else ''} for the next session."
    #     # if self.today_next_session_time and now < self.today_next_session_time:
    #     #     wait_minutes = int((self.today_next_session_time - now).total_seconds() // 60)
    #     #     return False, f"Please wait {wait_minutes} minutes for the next session."

    #     return True, "You can start a session."

    # def start_session(self):
    #     """
    #     Start a new session:
    #     - Deduct 1 from today's remaining sessions.
    #     - Update last and next session times.
    #     """
    #     now = timezone.now()
    #     can_start, message = self.can_start_session()
    #     if not can_start:
    #         return False, message

    #     self.today_sessions_remaining -= 1
    #     self.today_last_session_time = now
    #     # self.today_next_session_time = now + timedelta(hours=1)
    #     # self.today_next_session_time = now + timedelta(minutes=2)
    #     self.today_next_session_time = now + timedelta(minutes=1)

    #     self.save()

    #     return True, "Session started successfully."

    # def __str__(self):
    #     return f"Free Trial - {self.user.email} ({self.start_free_trial_date})"
    
    
    
    
    

# ---------------------------
# Basic Monthly
# ---------------------------
class BasicMonthly(models.Model):
    STATUS_CHOICES = [
        ("Active", "Active"),
        ("Expired", "Expired"),
        ("Cancelled", "Cancelled"),
    ]
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name="basic_monthly")
    start_date = models.DateField()
    end_date = models.DateField()
    remaining_add_devices = models.IntegerField(default=0)   # always 0
    total_sessions_per_day = models.IntegerField(default=0)
    total_sessions_taken = models.IntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Active")
    last_reset_date = models.DateField(null=True, blank=True)  # NEW
    
    def reset_daily_sessions(self):
        today = localdate()
        if self.last_reset_date != today:
            self.total_sessions_per_day = 0
            self.last_reset_date = today
            self.save()

    def __str__(self):
        return f"Basic Monthly - {self.user.email}"


# ---------------------------
# Basic Yearly
# ---------------------------
class BasicYearly(models.Model):
    STATUS_CHOICES = [
        ("Active", "Active"),
        ("Expired", "Expired"),
        ("Cancelled", "Cancelled"),
    ]
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name="basic_yearly")
    start_date = models.DateField()
    end_date = models.DateField()
    remaining_add_devices = models.IntegerField(default=0)   # always 0
    total_sessions_per_day = models.IntegerField(default=0)
    total_sessions_taken = models.IntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Active")
    last_reset_date = models.DateField(null=True, blank=True)  # NEW
    
    def reset_daily_sessions(self):
        today = localdate()
        if self.last_reset_date != today:
            self.total_sessions_per_day = 0
            self.last_reset_date = today
            self.save()

    def __str__(self):
        return f"Basic Yearly - {self.user.email}"


# ---------------------------
# Family Monthly
# ---------------------------
class FamilyMonthly(models.Model):
    STATUS_CHOICES = [
        ("Active", "Active"),
        ("Expired", "Expired"),
        ("Cancelled", "Cancelled"),
    ]
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name="family_monthly")
    start_date = models.DateField()
    end_date = models.DateField()
    remaining_add_devices = models.IntegerField(default=2)   # can add 2 devices
    total_sessions_per_day = models.IntegerField(default=0)
    total_sessions_taken = models.IntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Active")
    last_reset_date = models.DateField(null=True, blank=True)  # NEW
    
    def reset_daily_sessions(self):
        today = localdate()
        if self.last_reset_date != today:
            self.total_sessions_per_day = 0
            self.last_reset_date = today
            self.save()

    def __str__(self):
        return f"Family Monthly - {self.user.email}"


# ---------------------------
# Family Yearly
# ---------------------------
class FamilyYearly(models.Model):
    STATUS_CHOICES = [
        ("Active", "Active"),
        ("Expired", "Expired"),
        ("Cancelled", "Cancelled"),
    ]
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name="family_yearly")
    start_date = models.DateField()
    end_date = models.DateField()
    remaining_add_devices = models.IntegerField(default=2)   # can add 2 devices
    total_sessions_per_day = models.IntegerField(default=0)
    total_sessions_taken = models.IntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Active")
    last_reset_date = models.DateField(null=True, blank=True)  # NEW
    
    def reset_daily_sessions(self):
        today = localdate()
        if self.last_reset_date != today:
            self.total_sessions_per_day = 0
            self.last_reset_date = today
            self.save()

    def __str__(self):
        return f"Family Yearly - {self.user.email}"
    
    
    
    
    
    
    


class Subscription(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    platform = models.CharField(max_length=20, choices=[("ios", "iOS"), ("android", "Android")])
    product_id = models.CharField(max_length=200)
    product_name = models.CharField(max_length=200,null=True, blank=True)
    purchase_token = models.TextField()
    start_date = models.DateTimeField()
    expiry_date = models.DateTimeField()
    package_price = models.CharField(max_length=200, null=True,blank=True)
    is_active = models.BooleanField(default=True)
    remaining_add_devices = models.IntegerField(default=0,null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    

