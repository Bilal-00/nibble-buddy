from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .models import BasicMonthly, BasicYearly, CustomUser, ContactUs, FamilyMonthly, FamilyYearly, SessionReport, AddNewDevice, MonitoringSetting, FreeTrial
import traceback
from django.core.mail import send_mail, BadHeaderError
from django.contrib.auth.hashers import check_password, make_password
import random
from django.utils.timezone import localtime, now
from datetime import timedelta
from django.contrib.auth import authenticate,login,logout
import re
import pytz
from django.core.exceptions import ValidationError
import datetime
from django.shortcuts import get_object_or_404
from datetime import date
from django.utils.timezone import localtime
from django.utils import timezone
from googleapiclient.errors import HttpError
from google.oauth2 import service_account
from googleapiclient.discovery import build
from datetime import datetime, timezone as dt_timezone
from django.utils import timezone
from datetime import datetime, timedelta, timezone as dt_timezone
from django.http import JsonResponse
from .models import CustomUser, FreeTrial, BasicMonthly, BasicYearly, FamilyMonthly, FamilyYearly, Subscription
from django.views.decorators.csrf import csrf_exempt
from googleapiclient.errors import HttpError
import requests
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .models import Subscription
from django.conf import settings
from google.oauth2 import service_account
from googleapiclient.discovery import build
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone as dj_timezone
# from datetime import datetime, timezone  # Python's timezone
from googleapiclient.errors import HttpError
from google.oauth2 import service_account
from googleapiclient.discovery import build
from .models import Subscription, CustomUser  # adjust to your app
from django.conf import settings

APPLE_PRODUCTION_URL = "https://buy.itunes.apple.com/verifyReceipt"
APPLE_SANDBOX_URL = "https://sandbox.itunes.apple.com/verifyReceipt"

def validate_email(email):
    return re.fullmatch(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,3}$", email)

@csrf_exempt  # Only for testing; remove in production if using CSRF
def signup(request):
    if request.method == "POST":
        first_name = request.POST.get("first_name")
        last_name = request.POST.get("last_name")
        email = request.POST.get("email")
        phone_number = request.POST.get("phone_number")
        password = request.POST.get("password")
        confirm_password = request.POST.get("confirm_password")

        # Basic validation
        if not all([first_name, last_name, email, password, confirm_password]):
            return JsonResponse({"status": "failed", "message": "All fields are required."})
        
        if not validate_email(email):
            return JsonResponse({"error": "Invalid email format", "status": "failed"})

        if password != confirm_password:
            return JsonResponse({"status": "failed", "message": "Passwords do not match."})
        
        

        if CustomUser.objects.filter(email=email).exists():
            return JsonResponse({"status": "failed", "message": "Email already exists."})

        # if CustomUser.objects.filter(phone_number=phone_number).exists():
        #     return JsonResponse({"status": "failed", "message": "Phone number already exists."})

        # Create user
        user = CustomUser(
            first_name=first_name,
            last_name=last_name,
            email=email,
            phone_number=phone_number,
            full_name=f"{first_name} {last_name}"
        )
        user.set_password(password)  # hashes the password
        user.save()
        
        # Create MonitoringSetting for this user
        MonitoringSetting.objects.create(
            user=user,
            default_setting="15",
            video_pause_setting="15",
            hand_to_mouth_setting="15"
        )

        return JsonResponse({
            "status": "success",
            "message": "User registered successfully with monitoring settings."
        })

    return JsonResponse({"status": "failed", "message": "Only POST method allowed."})

@csrf_exempt
def logout_view(request):
    if request.method == "POST":
        user_id = request.POST.get("user_id")
        if not user_id:
            return JsonResponse({"error": "user_id is required", "status": "failed"})
        try:
            user = CustomUser.objects.get(id=user_id)
        except CustomUser.DoesNotExist:
            return JsonResponse({"error": "User not found", "status": "failed"})
        
        return JsonResponse({
            "message": "Logout successful",
            "status": "success",
            "user_id": user.id
        })

    return JsonResponse({"error": "Only POST method allowed", "status": "failed"})

@csrf_exempt
def forgot_password(request):
    if request.method == "POST":
        email = request.POST.get("email")

        if not email:
            return JsonResponse({"error": "Email is required", "status": "failed"})

        try:
            user = CustomUser.objects.get(email=email)
        except CustomUser.DoesNotExist:
            return JsonResponse({"error": "User with this email does not exist","status": "failed"})

        # Generate OTP for password reset
        otp = user.generate_reset_otp()

        # Send OTP via email
        try:
            send_mail(
                subject="Password Reset OTP for Meal-Monitoring App",
                message=f"Your OTP for password reset is {otp}. It is valid for 15 minutes.",
                from_email=settings.EMAIL_HOST_USER,
                recipient_list=[email],
            )
        except Exception as e:
            print("Email sending error:", str(e))
            traceback.print_exc()
            return JsonResponse({"error": "Failed to send OTP email","status": "failed"})

        return JsonResponse({"message": "Password reset OTP sent to email", "status": "success", "otp": otp})

    return JsonResponse({"error": "Only POST method allowed","status": "failed"})

@csrf_exempt
def reset_password(request):
    if request.method == "POST":
        email = request.POST.get("email")
        otp = request.POST.get("otp")

        if not email or not otp:
            return JsonResponse({"error": "Email and OTP are required","status": "failed"})

        try:
            user = CustomUser.objects.get(email=email)
        except CustomUser.DoesNotExist:
            return JsonResponse({"error": "User with this email does not exist","status": "failed"})

        if not user.is_reset_otp_valid() or user.reset_otp != otp:
            return JsonResponse({"error": "Invalid or expired OTP","status": "failed"})
        
        user.is_verified = True
        user.save()  
        return JsonResponse({"message": "OTP is valid","status": "success"})

    return JsonResponse({"error": "Only POST method allowed","status": "failed"})

@csrf_exempt
def change_password(request):
    if request.method == "POST":
        email = request.POST.get("email")  # Identify user
        new_password = request.POST.get("new_password")
        confirm_new_password = request.POST.get("confirm_new_password")

        if not email or not new_password or not confirm_new_password:
            return JsonResponse({"error": "Email, new password, and confirm new password are required","status": "failed"}, status=400)

        if new_password != confirm_new_password:
            return JsonResponse({"error": "Passwords do not match", "status": "failed"})

        # if not validate_password(new_password):
        #     return JsonResponse({
        #         "error": "Password must be at least 8 characters long, including one uppercase letter, one number, and one special character.", "status": "failed"
        #     })

        try:
            user = CustomUser.objects.get(email=email)
        except CustomUser.DoesNotExist:
            return JsonResponse({"error": "User not found", "status": "failed"})

        # Update password
        user.password = make_password(new_password)
        user.save()

        return JsonResponse({"message": "Password changed successfully", "status": "success"})

    return JsonResponse({"error": "Only POST method allowed", "status": "failed"})

@csrf_exempt
def send_verification_otp(request):
    if request.method != "POST":
        return JsonResponse({
            "status": "failed",
            "message": "Only POST method is allowed"
        })

    email = request.POST.get("email")
    if not email:
        return JsonResponse({
            "status": "failed",
            "message": "Email is required"
        })
        
    if not validate_email(email):
        return JsonResponse({"error": "Invalid email format", "status": "failed"})

    try:
        user = CustomUser.objects.get(email=email)
    except CustomUser.DoesNotExist:
        return JsonResponse({
            "status": "failed",
            "message": "User not found"
        })

    # Generate 4-digit OTP
    otp = random.randint(1000, 9999)

    # Save OTP in user model (you need an `otp` field in CustomUser)
    user.otp = otp
    user.otp_created_at = now()
    user.save()

    # Send OTP via email
    try:
        send_mail(
            subject="Your Verification OTP for Meal Monitoring App",
            message=f"Your OTP code is {otp}. It will expire in 30 minutes.",
            from_email=settings.EMAIL_HOST_USER,
            recipient_list=[email],
            fail_silently=False,
        )
        # send_mail(
        #     'Test',
        #     'Test message',
        #     'info@nibblebuddy.com',
        #     ['m.tayyab@projectz.io'],  # Use YOUR real Gmail
        #     fail_silently=False,
        # )
    except Exception as e:
        return JsonResponse({
            "status": "failed",
            "message": f"Failed to send email: {str(e)}"
        })

    return JsonResponse({
        "status": "success",
        "message": "OTP sent successfully",
        "email": email,
        "otp": otp  # Optional: return OTP for testing purposes (remove in production)
    })

@csrf_exempt
def verify_otp(request):
    if request.method != "POST":
        return JsonResponse({
            "status": "failed",
            "error": "Only POST method is allowed"
        })

    email = request.POST.get("email")
    otp = request.POST.get("otp")

    if not email or not otp:
        return JsonResponse({
            "status": "failed",
            "error": "Email and OTP are required"
        })

    try:
        user = CustomUser.objects.get(email=email)
    except CustomUser.DoesNotExist:
        return JsonResponse({
            "status": "failed",
            "error": "User not found"
        })

    # Check if OTP matches
    if user.otp != otp:
        return JsonResponse({
            "status": "failed",
            "error": "Invalid OTP"
        })

    #  Use your model method to check expiry
    if not user.is_otp_valid():
        return JsonResponse({
            "status": "failed",
            "error": "OTP expired"
        })

    #  Mark user as verified
    user.is_verified = True
    user.otp = None
    user.otp_created_at = None
    user.save()

    return JsonResponse({
        "status": "success",
        "message": "OTP verified successfully"
    })
@csrf_exempt
def login_view(request):
    if request.method != "POST":
        return JsonResponse({"status": "failed", "error": "Invalid request method"})

    email = request.POST.get("email")
    password = request.POST.get("password")

    if not email or not password:
        return JsonResponse({"status": "failed", "error": "Email and password are required"})

    try:
        user = CustomUser.objects.get(email=email)
    except CustomUser.DoesNotExist:
        return JsonResponse({"status": "failed", "error": "User not found"})

    # ✅ Authenticate
    user = authenticate(username=email, password=password)
    if user is None:
        return JsonResponse({"status": "failed", "error": "Invalid password"})

    if not user.is_verified:
        return JsonResponse({"status": "failed", "error": "Account not verified. Please verify your email."})

    try:
        # ---------------------------------------------------------------------
        # ✅ ✅ STEP 1 — CHILD USER HANDLING
        # ---------------------------------------------------------------------
        parent_user = None

        if user.is_child_user:
            parent_device = AddNewDevice.objects.filter(email=user.email).first()
            if parent_device:
                parent_user = parent_device.user

        # ✅ Always use parent if exists
        target_user = parent_user if parent_user else user

        # ---------------------------------------------------------------------
        # ✅ ✅ STEP 2 — GET PARENT (OR USER) SUBSCRIPTION
        # ---------------------------------------------------------------------
        subscription = Subscription.objects.filter(user=target_user).order_by("-created_at").first()
        current_time = timezone.now()

        is_active = subscription.is_active if subscription else False

        # ✅ Auto-expire old subscriptions
        if subscription and is_active and subscription.expiry_date <= current_time:
            subscription.is_active = False
            subscription.save(update_fields=["is_active"])
            is_active = False

        # ---------------------------------------------------------------------
        # ✅ ✅ STEP 3 — CHILD-SPECIFIC RULE:
        # If child user AND parent has Basic Monthly / Basic Yearly → deactivate access
        # ---------------------------------------------------------------------
        if user.is_child_user and subscription:
            if subscription.product_name in ["Basic Monthly", "Basic Yearly"]:
                is_active = False   # ✅ Force deactivate for child plan

        # ---------------------------------------------------------------------
        # ✅ ✅ STEP 4 — FREE TRIAL (ALWAYS USING target_user)
        # ---------------------------------------------------------------------
        try:
            free_trial = FreeTrial.objects.get(user=target_user)
            has_free_trial = True
            free_trial_subscription = free_trial.free_trial_subscription
            days_remaining = free_trial.days_remaining
            today_sessions_remaining = free_trial.today_sessions_remaining
            today_next_session_time = (
                free_trial.today_next_session_time.strftime("%Y-%m-%d %H:%M:%S")
                if free_trial.today_next_session_time else None
            )
        except FreeTrial.DoesNotExist:
            free_trial = None
            has_free_trial = False
            free_trial_subscription = None
            days_remaining = None
            today_sessions_remaining = None
            today_next_session_time = None

        # ---------------------------------------------------------------------
        # ✅ ✅ STEP 5 — FINAL RESPONSE
        # ---------------------------------------------------------------------
        return JsonResponse({
            "status": "success",
            "user_id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "phone_number": user.phone_number,
            "is_child_user": user.is_child_user,
            "pin": user.pin,

            # Parent info if child
            "parent_user_id": parent_user.id if parent_user else None,

            # Subscription info
            "product_id": subscription.product_id if subscription else None,
            # "package_name": subscription.product_name if subscription else None,
            "package_name": (
                subscription.product_name
                if subscription and subscription.product_name
                else "Free Trial" if has_free_trial
                else None
            ),
            # "package_price": subscription.package_price if subscription else None,
            # "package_start_date": subscription.start_date.strftime("%Y-%m-%d") if subscription else None,
            # "package_end_date": subscription.expiry_date.strftime("%Y-%m-%d") if subscription else None,
            "package_price": (
                subscription.package_price
                if subscription and subscription.package_price
                else free_trial.package_price if has_free_trial
                else None
            ),
            "package_start_date": (
                subscription.start_date.strftime("%Y-%m-%d")
                if subscription and subscription.start_date
                else free_trial.start_free_trial_date.strftime("%Y-%m-%d")
                if has_free_trial and free_trial.start_free_trial_date
                else None
            ),
            "package_end_date": (
                subscription.expiry_date.strftime("%Y-%m-%d")
                if subscription and subscription.expiry_date
                else free_trial.end_free_trial_date.strftime("%Y-%m-%d")
                if has_free_trial and free_trial.end_free_trial_date
                else None
            ),


            "remaining_add_devices": subscription.remaining_add_devices if subscription else 0,
            "is_active": is_active,

            # Free trial info
            "free_trial_subscription": free_trial_subscription,
            "days_remaining": days_remaining,
            "today_sessions_remaining": today_sessions_remaining,
            "today_next_session_time": today_next_session_time,
        })

    except Exception as e:
        print("Login error:", str(e))
        return JsonResponse({"status": "failed", "error": str(e)})

# @csrf_exempt
# def login_view(request):
#     if request.method != "POST":
#         return JsonResponse({"status": "failed", "error": "Invalid request method"})

#     email = request.POST.get("email")
#     password = request.POST.get("password")

#     if not email or not password:
#         return JsonResponse({"status": "failed", "error": "Email and password are required"})

#     try:
#         user = CustomUser.objects.get(email=email)
#     except CustomUser.DoesNotExist:
#         return JsonResponse({"status": "failed", "error": "User not found"})

#     user = authenticate(username=email, password=password)
#     if user is None:
#         return JsonResponse({"status": "failed", "error": "Invalid password"})

#     if not user.is_verified:
#         return JsonResponse({"status": "failed", "error": "Account not verified. Please verify your email."})

#     try:
#         # --- If child user, get parent user ---
#         parent_user = None
#         if user.is_child_user:
#             parent_device = AddNewDevice.objects.filter(email=user.email).first()
#             if parent_device:
#                 parent_user = parent_device.user  # FK → parent CustomUser
#             if subscription.product_name in ["Basic Monthly", "Basic Yearly"]:
#                 is_active = False

#         # Use parent for subscription/trial lookup if exists
#         target_user = parent_user if parent_user else user

#         # --- Get latest subscription ---
#         subscription = Subscription.objects.filter(user=target_user).order_by('-created_at').first()
#         current_time = timezone.now()
        
#         is_active = subscription.is_active if subscription else False

#         # ✅ Auto-deactivate expired subscriptions
#         if subscription and is_active and subscription.expiry_date <= current_time:
#             subscription.is_active = False
#             subscription.save(update_fields=["is_active"])
#             is_active = False
        
        

#         # --- Get Free Trial Info ---
#         try:
#             free_trial = FreeTrial.objects.get(user=target_user)
#             free_trial_subscription = free_trial.free_trial_subscription
#             days_remaining = free_trial.days_remaining
#             today_sessions_remaining = free_trial.today_sessions_remaining
#             today_next_session_time = (
#                 free_trial.today_next_session_time.strftime("%Y-%m-%d %H:%M:%S")
#                 if free_trial.today_next_session_time else None
#             )
#         except FreeTrial.DoesNotExist:
#             free_trial_subscription = None
#             days_remaining = None
#             today_sessions_remaining = None
#             today_next_session_time = None

#         # --- Build Response ---
#         return JsonResponse({
#             "status": "success",
#             "user_id": user.id,
#             "email": user.email,
#             "full_name": user.full_name,
#             "phone_number": user.phone_number,
#             "is_child_user": user.is_child_user,
#             "pin": user.pin,

#             # Include parent user ID if applicable
#             "parent_user_id": parent_user.id if parent_user else None,

#             # Subscription info (from parent or self)
#             "product_id": subscription.product_id if subscription else None,
#             "package_name": subscription.product_name if subscription else None,
#             "package_price": subscription.package_price if subscription else None,
#             "package_start_date": subscription.start_date.strftime("%Y-%m-%d") if subscription else None,
#             "package_end_date": subscription.expiry_date.strftime("%Y-%m-%d") if subscription else None,
#             "remaining_add_devices": subscription.remaining_add_devices if subscription else 0,
#             "is_active": is_active,

#             # Free trial info (from parent or self)
#             "free_trial_subscription": free_trial_subscription,
#             "days_remaining": days_remaining,
#             "today_sessions_remaining": today_sessions_remaining,
#             "today_next_session_time": today_next_session_time,
#         })

#     except Exception as e:
#         print("Login error:", str(e))
#         return JsonResponse({
#             "status": "failed",
#             "error": str(e),
#         })

# @csrf_exempt
# def login_view(request):
#     if request.method != "POST":
#         return JsonResponse({"status": "failed", "error": "Invalid request method"})

#     email = request.POST.get("email")
#     password = request.POST.get("password")

#     if not email or not password:
#         return JsonResponse({"status": "failed", "error": "Email and password are required"})

#     try:
#         user = CustomUser.objects.get(email=email)
#     except CustomUser.DoesNotExist:
#         return JsonResponse({"status": "failed", "error": "User not found"})

#     user = authenticate(username=email, password=password)
#     if user is None:
#         return JsonResponse({"status": "failed", "error": "Invalid password"})

#     if not user.is_verified:
#         return JsonResponse({"status": "failed", "error": "Account not verified. Please verify your email."})

#     try:
#         # --- Get latest subscription ---
#         subscription = Subscription.objects.filter(user=user).order_by('-created_at').first()
#         current_time = timezone.now()
#         is_active = subscription.is_active if subscription else False

#         # ✅ If active but expired, deactivate it in DB
#         if subscription and is_active and subscription.expiry_date <= current_time:
#             subscription.is_active = False
#             subscription.save(update_fields=["is_active"])
#             is_active = False

#         # --- Get Free Trial Info ---
#         try:
#             free_trial = FreeTrial.objects.get(user=user)
#             free_trial_subscription = free_trial.free_trial_subscription
#             days_remaining = free_trial.days_remaining
#             today_sessions_remaining = free_trial.today_sessions_remaining
#             today_next_session_time = (
#                 free_trial.today_next_session_time.strftime("%Y-%m-%d %H:%M:%S")
#                 if free_trial.today_next_session_time else None
#             )
#         except FreeTrial.DoesNotExist:
#             free_trial_subscription = None
#             days_remaining = None
#             today_sessions_remaining = None
#             today_next_session_time = None

#         # --- Build Response ---
#         return JsonResponse({
#             "status": "success",
#             "user_id": user.id,
#             "email": user.email,
#             "full_name": user.full_name,
#             "phone_number": user.phone_number,
#             "is_child_user": user.is_child_user,
#             "pin": user.pin,
#             "product_id": subscription.product_id if subscription else None,
#             "package_name": subscription.product_name if subscription else None,
#             "package_price": subscription.package_price if subscription else None,
#             "package_start_date": subscription.start_date.strftime("%Y-%m-%d") if subscription else None,
#             "package_end_date": subscription.expiry_date.strftime("%Y-%m-%d") if subscription else None,
#             "remaining_add_devices": subscription.remaining_add_devices if subscription else 0,
#             "is_active": is_active,
#             "free_trial_subscription": free_trial_subscription,
#             "days_remaining": days_remaining,
#             "today_sessions_remaining": today_sessions_remaining,
#             "today_next_session_time": today_next_session_time,
#         })

#     except Exception as e:
#         return JsonResponse({
#             "status": "failed",
#             "error": str(e)
#         })


@csrf_exempt
def update_pin(request):
    if request.method == "POST":
        email = request.POST.get("email")
        new_pin = request.POST.get("new_pin")

        # 1. Validation
        if not email or not new_pin:
            return JsonResponse({"status": "failed", "error": "Email and new PIN are required"})

        if not re.match(r"^\d{4}$", new_pin):
            return JsonResponse({"status": "failed", "error": "PIN must be exactly 4 digits"})

        try:
            user = CustomUser.objects.get(email=email)
        except CustomUser.DoesNotExist:
            return JsonResponse({"status": "failed", "error": "User not found"})

        # 2. Update PIN
        user.pin = new_pin
        user.save()

        return JsonResponse({"status": "success", "message": "PIN updated successfully"})

    return JsonResponse({"status": "failed", "error": "Invalid request method"})

@csrf_exempt
def verify_pin(request):
    if request.method == "POST":
        email = request.POST.get("email")
        pin = request.POST.get("pin")

        if not email or not pin:
            return JsonResponse({
                "status": "failed",
                "error": "Email and PIN are required."
            })

        try:
            user = CustomUser.objects.get(email=email)
        except CustomUser.DoesNotExist:
            return JsonResponse({
                "status": "failed",
                "error": "User not found."
            })

        if user.pin == pin:
            return JsonResponse({
                "status": "success",
                "message": "PIN verified successfully."
            })
        else:
            return JsonResponse({
                "status": "failed",
                "error": "Invalid PIN."
            })

    return JsonResponse({
        "status": "failed",
        "error": "Invalid request method."
    })

@csrf_exempt
def contact_us_api(request):
    if request.method != "POST":
        return JsonResponse({
            "status": "failed",
            "error": "Only POST method is allowed"
        })

    # Extract from form data
    user_id = request.POST.get("user_id")  
    name = request.POST.get("name")
    email = request.POST.get("email")
    phone_number = request.POST.get("phone_number")
    subject = request.POST.get("subject")
    message = request.POST.get("message")

    # Validation
    if not all([name, email, subject, message]):
        return JsonResponse({
            "status": "failed",
            "error": "Name, email, subject, and message are required"
        })

    # Get user if ID is provided
    user = None
    if user_id:
        try:
            user = CustomUser.objects.get(id=user_id)
        except CustomUser.DoesNotExist:
            return JsonResponse({
                "status": "failed",
                "error": "User not found"
            })

    # Save contact message
    contact = ContactUs.objects.create(
        user=user,
        name=name,
        email=email,
        phone_number=phone_number,
        subject=subject,
        message=message
    )

    return JsonResponse({
        "status": "success",
        "message": "Your message has been submitted successfully",
        "id": contact.id,
        "name": contact.name,
        "email": contact.email,
        "phone_number": contact.phone_number,
        "subject": contact.subject,
        "message": contact.message,
        "created_at": contact.created_at.strftime("%Y-%m-%d %I:%M %p"),
        
    })

@csrf_exempt
def create_session_report(request):
    """API to create a session report from form-data (date & time from frontend)."""
    if request.method != "POST":
        return JsonResponse({
            "status": "failed",
            "error": "Only POST method is allowed"
        })

    # Extract form-data
    user_id = request.POST.get("user_id")
    date_str = request.POST.get("date")           # Expected: "27/07/2025"
    time_str = request.POST.get("time")           # Expected: "1:35 PM"
    total_session_time = request.POST.get("total_session_time")
    active_eating_time = request.POST.get("active_eating_time")
    idle_time = request.POST.get("idle_time")
    number_of_pausing = request.POST.get("number_of_pausing")

    # Validate required fields
    if not all([user_id, date_str, time_str, total_session_time, active_eating_time, idle_time, number_of_pausing]):
        return JsonResponse({
            "status": "failed",
            "error": "All fields are required"
        })

    # Validate user
    try:
        user = CustomUser.objects.get(id=user_id)
    except CustomUser.DoesNotExist:
        return JsonResponse({
            "status": "failed",
            "error": "User not found"
        })

    # Parse date and time from frontend
    try:
        parsed_date = datetime.datetime.strptime(date_str, "%d/%m/%Y").date()
        parsed_time = datetime.datetime.strptime(time_str, "%I:%M %p").time()
    except ValueError:
        return JsonResponse({
            "status": "failed",
            "error": "Invalid date or time format. Date must be DD/MM/YYYY and time must be hh:mm AM/PM"
        })

    # Save to database
    report = SessionReport.objects.create(
        user=user,
        date=parsed_date,
        time=parsed_time,
        total_session_time=total_session_time,
        active_eating_time=active_eating_time,
        idle_time=idle_time,
        number_of_pausing=int(number_of_pausing)
    )

    return JsonResponse({
        "status": "success",
        "message": "Session report created successfully",
        "id": report.id,
        "usr_id": report.user.id,
        "date": parsed_date.strftime("%d/%m/%Y"),
        "time": parsed_time.strftime("%I:%M %p"),
        "total_session_time": report.total_session_time,
        "active_eating_time": report.active_eating_time,
        "idle_time": report.idle_time,
        "number_of_pausing": report.number_of_pausing,
        
    })

@csrf_exempt
def list_session_reports(request):
    if request.method != "GET":
        return JsonResponse({
            "status": "failed",
            "error": "Only GET method is allowed"
        })

    user_id = request.GET.get("user_id")
    if not user_id:
        return JsonResponse({
            "status": "failed",
            "error": "user_id is required"
        })

    try:
        user = CustomUser.objects.get(id=user_id)
    except CustomUser.DoesNotExist:
        return JsonResponse({
            "status": "failed",
            "error": "User not found"
        })

    reports = SessionReport.objects.filter(user=user).order_by("-date", "-time")
    data = [
        {
            "id": report.id,
            "date": report.date.strftime("%d/%m/%Y"),
            "time": report.time.strftime("%I:%M %p"),
            "total_session_time": report.total_session_time,
            "active_eating_time": report.active_eating_time,
            "idle_time": report.idle_time,
            "number_of_pausing": report.number_of_pausing
        }
        for report in reports
    ]

    return JsonResponse({
        "status": "success",
        "message": f"{len(data)} session reports found",
        "data": data
    })

@csrf_exempt
def edit_profile(request):
    if request.method != "POST":
        return JsonResponse({
            "status": "failed",
            "error": "Only POST method is allowed"
        })

    user_id = request.POST.get("user_id")
    full_name = request.POST.get("full_name")
    email = request.POST.get("email")
    phone_number = request.POST.get("phone_number")
    # password = request.POST.get("password")

    if not user_id:
        return JsonResponse({
            "status": "failed",
            "error": "user_id is required"
        })

    try:
        user = CustomUser.objects.get(id=user_id)
    except CustomUser.DoesNotExist:
        return JsonResponse({
            "status": "failed",
            "error": "User not found"
        })

    # Update full_name
    if full_name:
        user.full_name = full_name

    # Update email (check uniqueness)
    if email:
        if CustomUser.objects.exclude(id=user.id).filter(email=email).exists():
            return JsonResponse({
                "status": "failed",
                "error": "Email already in use"
            })
        user.email = email

    # Update phone number (check uniqueness)
    # if phone_number:
    #     if CustomUser.objects.exclude(id=user.id).filter(phone_number=phone_number).exists():
    #         return JsonResponse({
    #             "status": "failed",
    #             "error": "Phone number already in use"
    #         })
        user.phone_number = phone_number

    # Update password
    # if password:
    #     user.password = make_password(password)

    user.save()

    return JsonResponse({
        "status": "success",
        "message": "Profile updated successfully",
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "phone_number": user.phone_number
        }
    })


@csrf_exempt
def add_new_device(request):
    if request.method != "POST":
        return JsonResponse({"status": "failed", "error": "Invalid request method."})

    try:
        # --- Get form data ---
        first_name = request.POST.get("first_name")
        last_name = request.POST.get("last_name")
        email = request.POST.get("email")
        password = request.POST.get("password")
        confirm_password = request.POST.get("confirm_password")
        user_id = request.POST.get("user_id")  # Parent ID
        package_name = request.POST.get("package_name")  # From frontend
        
        # --- Validate input ---

        subscription = Subscription.objects.filter(user_id=user_id).first()  # Validate user_id exists
        add_devices = AddNewDevice.objects.filter(user_id=user_id).count()
        print("Subscription fetched for user_id:", user_id, "->", subscription)
        
        if AddNewDevice.objects.filter(email=email).exists():
            return JsonResponse({"status": "failed", "message": "Email already exists."})
        if not subscription:
            return JsonResponse({"status": "failed", "error": "Parent user not found any subscription."})
        if subscription.product_name.lower() not in ["family monthly", "family yearly"]:
            return JsonResponse({"status": "failed", "error": "Only Family subscription can add devices."})
        if subscription.remaining_add_devices <= 0:
            return JsonResponse({"status": "failed", "error": "Add more devices quota exceeded."})
        if not all([first_name, last_name, email, password, confirm_password, user_id, package_name]):
            return JsonResponse({"status": "failed", "error": "All fields are required."})

        if add_devices >= 2:
            return JsonResponse({"status": "failed", "error": "You have already added maximum number of devices."})
        

        if not validate_email(email):
            return JsonResponse({"status": "failed", "error": "Invalid email format."})

        if password != confirm_password:
            return JsonResponse({"status": "failed", "error": "Passwords do not match."})

        if CustomUser.objects.filter(email=email).exists():
            return JsonResponse({"status": "failed", "error": "Email already exists."})

        # --- Get parent user ---
        parent_user = get_object_or_404(CustomUser, id=user_id)

        # ✅ Normalize package name from frontend
        normalized_package = package_name.strip().lower()
        print("Received package_name from frontend:", repr(normalized_package))

        # ✅ Only Family plans can add child devices
        if normalized_package not in ["family monthly", "family yearly"]:
            return JsonResponse({
                "status": "failed",
                "error": "Child users can only be added for Family subscriptions."
            })

        # --- Send OTP email ---
        otp = str(random.randint(1000, 9999))
        send_mail(
            subject="Your Verification OTP for Meal Monitoring App",
            message=f"Your OTP is {otp}. It will expire in 30 minutes.",
            from_email=settings.EMAIL_HOST_USER,
            recipient_list=[email],
            fail_silently=False,
        )

        # --- Save device info ---
        AddNewDevice.objects.create(
            user=parent_user,
            first_name=first_name,
            last_name=last_name,
            email=email,
            password=make_password(password)
        )

        # --- Create new child CustomUser ---
        new_user = CustomUser.objects.create(
            email=email,
            full_name=f"{first_name} {last_name}",
            password=make_password(password),
            first_name=first_name,
            last_name=last_name,
            phone_number=parent_user.phone_number,
            last_login=now(),
            is_child_user=True,
            is_verified=False,
            parent=parent_user,   # ✅ Add this line
        )

        # --- Generate OTP ---
        
        new_user.otp = otp
        new_user.otp_created_at = now()
        new_user.save()

        # --- Send OTP email ---
        # send_mail(
        #     subject="Your Verification OTP for Meal Monitoring App",
        #     message=f"Your OTP is {otp}. It will expire in 30 minutes.",
        #     from_email="info@nibblebuddy.com",
        #     recipient_list=[email],
        #     fail_silently=False,
        # )

        return JsonResponse({
            "status": "success",
            "message": "Device added successfully. OTP sent to email.",
            "device_user_id": new_user.id,
            "otp": otp  # ⚠️ For debugging only, remove later
        })
        
    except ValidationError as ve:
        # ✅ Convert ValidationError to plain string (not list)
        error_message = " ".join(ve.messages) if hasattr(ve, "messages") else str(ve)
        return JsonResponse({"status": "failed", "error": error_message})

    except Exception as e:
        error_message = str(e)
        print("Error in add_new_device:", error_message)
        return JsonResponse({"status": "failed", "error": error_message})


# @csrf_exempt
# def add_new_device(request):
#     if request.method != "POST":
#         return JsonResponse({"status": "failed", "error": "Invalid request method."})

#     try:
#         first_name = request.POST.get("first_name")
#         last_name = request.POST.get("last_name")
#         email = request.POST.get("email")
#         password = request.POST.get("password")
#         confirm_password = request.POST.get("confirm_password")
#         user_id = request.POST.get("user_id")  # Owner of the device (existing CustomUser)

#         # Validate required fields
#         if not all([first_name, last_name, email, password, confirm_password, user_id]):
#             return JsonResponse({"status": "failed", "error": "All fields are required."})
        
#         if not validate_email(email):
#                 return JsonResponse({"error": "Invalid email format", "status": "failed"})

#         # Check password match
#         if password != confirm_password:
#             return JsonResponse({"status": "failed", "error": "Passwords do not match."})

#         # Check if email already exists
#         if CustomUser.objects.filter(email=email).exists():
#             return JsonResponse({"status": "failed", "error": "Email already exists."})

#         # Get the parent user (device owner)
#         parent_user = get_object_or_404(CustomUser, id=user_id)

#         # Save in AddNewDevice table
#         AddNewDevice.objects.create(
#             user=parent_user,
#             first_name=first_name,
#             last_name=last_name,
#             email=email,
#             password=make_password(password)
#         )
        
#         # Create new CustomUser for device (child user)
#         new_user = CustomUser.objects.create(
#             email=email,
#             full_name=f"{first_name} {last_name}",
#             password=make_password(password),
#             first_name=first_name,
#             last_name=last_name,
#             phone_number=parent_user.phone_number,
#             is_child_user=True,
#             is_verified=False
#         )

#         # 🔑 Copy subscription from parent
#         subscription_models = {
#             "basic_monthly": BasicMonthly,
#             "basic_yearly": BasicYearly,
#             "family_monthly": FamilyMonthly,
#             "family_yearly": FamilyYearly,
#         }

#         for sub_field, sub_model in subscription_models.items():
#             if hasattr(parent_user, sub_field):
#                 parent_sub = getattr(parent_user, sub_field)

#                 # Create a subscription for the child user with same details
#                 sub_model.objects.create(
#                     user=new_user,
#                     start_date=parent_sub.start_date,
#                     end_date=parent_sub.end_date,
#                     remaining_add_devices=0,
#                     total_sessions_per_day=0,
#                     total_sessions_taken=0,
#                     status=parent_sub.status,
#                     last_reset_date=parent_sub.last_reset_date
#                 )
#                 break  # Only one package can exist

#         # Generate OTP
#         otp = str(random.randint(1000, 9999))
#         new_user.otp = otp
#         new_user.otp_created_at = now()
#         new_user.save()

#         # Send OTP email
#         send_mail(
#             subject="Your Verification OTP for Meal Monitoring App",
#             message=f"Your OTP is {otp}. It will expire in 30 minutes.",
#             from_email="info@nibblebuddy.com",
#             recipient_list=[email],
#             fail_silently=False,
#         )

#         return JsonResponse({
#             "status": "success",
#             "message": "Device added successfully. OTP sent to email.",
#             "device_user_id": new_user.id,
#             "otp": otp  # ⚠️ Remove in production for security
#         })

#     except Exception as e:
#         # ✅ Convert list to plain string
#         error_message = e.messages[0] if hasattr(e, "messages") else str(e)
#         return JsonResponse({"status": "failed", "error": error_message})

@csrf_exempt
def update_monitoring_setting(request):
    if request.method != "POST":
        return JsonResponse({"status": "failed", "error": "Only POST method is allowed."})

    user_id = request.POST.get("user_id")
    if not user_id:
        return JsonResponse({"status": "failed", "error": "user_id is required."})

    try:
        user = CustomUser.objects.get(id=user_id)
    except CustomUser.DoesNotExist:
        return JsonResponse({"status": "failed", "error": "User not found."})

    try:
        setting = user.monitoring_setting.first()
    except MonitoringSetting.DoesNotExist:
        return JsonResponse({"status": "failed", "error": "Monitoring setting not found for this user."})

    # Get new values from form-data (optional updates)
    default_setting = request.POST.get("default_setting")
    video_pause_setting = request.POST.get("video_pause_setting")
    hand_to_mouth_setting = request.POST.get("hand_to_mouth_setting")

    if default_setting:
        setting.default_setting = default_setting
    if video_pause_setting:
        setting.video_pause_setting = video_pause_setting
    if hand_to_mouth_setting:
        setting.hand_to_mouth_setting = hand_to_mouth_setting

    setting.save()

    return JsonResponse({
        "status": "success",
        "message": "Monitoring settings updated successfully.",
        "default_setting": setting.default_setting,
        "video_pause_setting": setting.video_pause_setting,
        "hand_to_mouth_setting": setting.hand_to_mouth_setting,
    })

@csrf_exempt
def start_subscription(request):
    if request.method != "POST":
        return JsonResponse({"status": "failed", "error": "Only POST method allowed."})

    user_id = request.POST.get("user_id")
    package_name = request.POST.get("package_name")
    remaining_add_devices = request.POST.get("remaining_add_devices")

    if not user_id:
        return JsonResponse({"status": "failed", "error": "user_id is required."})
    if not package_name:
        return JsonResponse({"status": "failed", "error": "package_name is required."})

    # Validate user
    try:
        user = CustomUser.objects.get(id=user_id)
    except CustomUser.DoesNotExist:
        return JsonResponse({"status": "failed", "error": "User not found."})

    today = date.today()

    # --- Remove all previous subscriptions for this user ---
    # FreeTrial.objects.filter(user=user).delete()
    BasicMonthly.objects.filter(user=user).delete()
    BasicYearly.objects.filter(user=user).delete()
    FamilyMonthly.objects.filter(user=user).delete()
    FamilyYearly.objects.filter(user=user).delete()
    # -------------------------------------------------------

    # Handle packages
    if package_name == "Free Trial":
        free_trial = FreeTrial.objects.create(
            user=user,
            start_free_trial_date=today,
            free_trial_subscription=True,
            today_sessions_remaining=4,
            remaining_add_devices=remaining_add_devices
        )

        return JsonResponse({
            "status": "success",
            "message": "Free trial started successfully.",
            "user_id": user.id,
            "package_name": package_name,
            "start_date": free_trial.start_free_trial_date.strftime("%Y-%m-%d"),
            "free_trial_subscription": free_trial.free_trial_subscription,
        })

    elif package_name == "Basic Monthly":
        sub = BasicMonthly.objects.create(
            user=user,
            start_date=today,
            end_date=today + timedelta(days=30),
            remaining_add_devices=remaining_add_devices
        )

        return JsonResponse({
            "status": "success",
            "message": "Basic Monthly subscription started successfully.",
            "user_id": user.id,
            "package_name": package_name,
            "start_date": sub.start_date.strftime("%Y-%m-%d"),
            "end_date": sub.end_date.strftime("%Y-%m-%d"),
            "remaining_add_devices": sub.remaining_add_devices,
        })

    elif package_name == "Basic Yearly":
        sub = BasicYearly.objects.create(
            user=user,
            start_date=today,
            end_date=today + timedelta(days=365),
            remaining_add_devices=remaining_add_devices
        )

        return JsonResponse({
            "status": "success",
            "message": "Basic Yearly subscription started successfully.",
            "user_id": user.id,
            "package_name": package_name,
            "start_date": sub.start_date.strftime("%Y-%m-%d"),
            "end_date": sub.end_date.strftime("%Y-%m-%d"),
            "remaining_add_devices": sub.remaining_add_devices,
        })

    elif package_name == "Family Monthly":
        sub = FamilyMonthly.objects.create(
            user=user,
            start_date=today,
            end_date=today + timedelta(days=30),
            remaining_add_devices=remaining_add_devices
        )

        return JsonResponse({
            "status": "success",
            "message": "Family Monthly subscription started successfully.",
            "user_id": user.id,
            "package_name": package_name,
            "start_date": sub.start_date.strftime("%Y-%m-%d"),
            "end_date": sub.end_date.strftime("%Y-%m-%d"),
            "remaining_add_devices": sub.remaining_add_devices,
        })

    elif package_name == "Family Yearly":
        sub = FamilyYearly.objects.create(
            user=user,
            start_date=today,
            end_date=today + timedelta(days=365),
            remaining_add_devices=remaining_add_devices
        )

        return JsonResponse({
            "status": "success",
            "message": "Family Yearly subscription started successfully.",
            "user_id": user.id,
            "package_name": package_name,
            "start_date": sub.start_date.strftime("%Y-%m-%d"),
            "end_date": sub.end_date.strftime("%Y-%m-%d"),
            "remaining_add_devices": sub.remaining_add_devices,
        })

    else:
        return JsonResponse({"status": "failed", "error": "Invalid package name."})

@csrf_exempt
def start_session(request):
    if request.method == "POST":
        user_id = request.POST.get("user_id")
        package_name = request.POST.get("package_name")

        if package_name != "Free Trial":
            context = {
                "status": "success",
                "message": "Package is other than free trial"
            }
            return JsonResponse(context)

        if not user_id:
            return JsonResponse({"status": "failed", "error": "user_id is required"})

        try:
            user = CustomUser.objects.get(id=user_id)
        except CustomUser.DoesNotExist:
            return JsonResponse({"status": "failed", "error": "User not found"})

        free_trial = None
        subscription = None

        # ----------------------------
        # 1) Try Free Trial first
        # ----------------------------
        try:
            free_trial = user.free_trial
        except FreeTrial.DoesNotExist:
            pass

        # ----------------------------
        # 2) If no Free Trial, check paid subscriptions
        # ----------------------------
        if not free_trial:
            subscription_models = [
                "basic_monthly",
                "basic_yearly",
                "family_monthly",
                "family_yearly",
            ]

            for sub in subscription_models:
                if hasattr(user, sub):
                    subscription = getattr(user, sub)
                    break

            if not subscription:
                return JsonResponse({"status": "failed", "error": "No active subscription found for this user."})

        # ----------------------------
        # Handle session start
        # ----------------------------
        if free_trial:
            success, message = free_trial.start_session()
        else:
            # For paid subscriptions we assume always allowed (or add your logic here)
            success, message = True, "Session started successfully."

        if success:
            if subscription:
                # Reset daily counter if new day
                subscription.reset_daily_sessions()
                # Increment counters
                subscription.total_sessions_taken += 1
                subscription.total_sessions_per_day += 1
                subscription.save()

        response_data = {
            "status": "success" if success else "failed",
        }

        # Add trial-specific response data
        if free_trial:
            response_data.update({
                "days_remaining": free_trial.days_remaining,
                "today_sessions_remaining": free_trial.today_sessions_remaining,
                "today_last_session_time": localtime(free_trial.today_last_session_time).strftime("%Y-%m-%d %H:%M:%S") if free_trial.today_last_session_time else None,
                "today_next_session_time": localtime(free_trial.today_next_session_time).strftime("%Y-%m-%d %H:%M:%S") if free_trial.today_next_session_time else None,
                "free_trial_subscription": free_trial.free_trial_subscription,
            })

        # Add either message or error
        if success:
            response_data["message"] = message
        else:
            response_data["error"] = message

        return JsonResponse(response_data)

    return JsonResponse({"status": "failed", "error": "Only POST method allowed"})

@csrf_exempt
def get_user_info(request):
    if request.method != "POST":
        return JsonResponse({"status": "failed", "error": "Invalid request method"})

    user_id = request.POST.get("user_id")
    if not user_id:
        return JsonResponse({"status": "failed", "error": "user_id is required"})

    try:
        # --- Get User ---
        user = CustomUser.objects.get(id=user_id)
    except CustomUser.DoesNotExist:
        return JsonResponse({"status": "failed", "error": "User not found"})

    try:
        # --- If child user → get parent user ---
        parent_user = None
        if user.is_child_user:
            parent_device = AddNewDevice.objects.filter(email=user.email).first()
            if parent_device:
                parent_user = parent_device.user  # FK to parent CustomUser

        target_user = parent_user if parent_user else user

        # --- Get latest subscription for parent (or self) ---
        subscription = Subscription.objects.filter(user=target_user).order_by('-created_at').first()

        current_time = timezone.now()
        is_active = subscription.is_active if subscription else False

        # ✅ Check expiry and deactivate if needed
        if subscription and is_active and subscription.expiry_date <= current_time:
            subscription.is_active = False
            subscription.save(update_fields=["is_active"])
            is_active = False
            
        if user.is_child_user and subscription:
            if subscription.product_name in ["Basic Monthly", "Basic Yearly"]:
                is_active = False   # ✅ Force deactivate for child plan

        # --- Get Free Trial Info ---
        try:
            free_trial = FreeTrial.objects.get(user=target_user)
            has_free_trial = True
            free_trial_subscription = free_trial.free_trial_subscription
            days_remaining = free_trial.days_remaining
            today_sessions_remaining = free_trial.today_sessions_remaining
            today_next_session_time = (
                free_trial.today_next_session_time.strftime("%Y-%m-%d %H:%M:%S")
                if free_trial.today_next_session_time else None
            )
        except FreeTrial.DoesNotExist:
            free_trial = None
            has_free_trial = False
            free_trial_subscription = None
            days_remaining = None
            today_sessions_remaining = None
            today_next_session_time = None

        # --- Response ---
        return JsonResponse({
            "status": "success",
            # Child's own info
            "email": user.email,
            "full_name": user.full_name,
            "phone_number": user.phone_number,
            "is_child_user": user.is_child_user,
            "pin": user.pin,

            # Parent or self’s subscription info
            "parent_user_id": parent_user.id if parent_user else None,
            "product_id": subscription.product_id if subscription else None,
            # "package_name": subscription.product_name if subscription else None,
            # "package_price": subscription.package_price if subscription else None,
            # "package_start_date": subscription.start_date.strftime("%Y-%m-%d") if subscription else None,
            # "package_end_date": subscription.expiry_date.strftime("%Y-%m-%d") if subscription else None,
            "package_name": (
                subscription.product_name
                if subscription and subscription.product_name
                else "Free Trial" if has_free_trial
                else None
            ),
            "package_price": (
                subscription.package_price
                if subscription and subscription.package_price
                else free_trial.package_price if has_free_trial
                else None
            ),
            "package_start_date": (
                subscription.start_date.strftime("%Y-%m-%d")
                if subscription and subscription.start_date
                else free_trial.start_free_trial_date.strftime("%Y-%m-%d")
                if has_free_trial and free_trial.start_free_trial_date
                else None
            ),
            "package_end_date": (
                subscription.expiry_date.strftime("%Y-%m-%d")
                if subscription and subscription.expiry_date
                else free_trial.end_free_trial_date.strftime("%Y-%m-%d")
                if has_free_trial and free_trial.end_free_trial_date
                else None
            ),


            "remaining_add_devices": subscription.remaining_add_devices if subscription else 0,
            "is_active": is_active,

            # Parent or self’s free trial info
            "free_trial_subscription": free_trial_subscription,
            "days_remaining": days_remaining,
            "today_sessions_remaining": today_sessions_remaining,
            "today_next_session_time": today_next_session_time,
        })

    except Exception as e:
        return JsonResponse({
            "status": "failed",
            "error": str(e),
        })
# @csrf_exempt
# def get_user_info(request):
#     if request.method != "POST":
#         return JsonResponse({"status": "failed", "error": "Invalid request method"})

#     user_id = request.POST.get("user_id")
#     if not user_id:
#         return JsonResponse({"status": "failed", "error": "user_id is required"})

#     # --- Get User ---
#     try:
#         user = CustomUser.objects.get(id=user_id)
#     except CustomUser.DoesNotExist:
#         return JsonResponse({"status": "failed", "error": "User not found"})

#     try:
#         # --- Get latest subscription ---
#         subscription = Subscription.objects.filter(user=user).order_by('-created_at').first()

#         current_time = timezone.now()
#         is_active = subscription.is_active if subscription else False

#         # ✅ If active, verify expiry date and update DB if expired
#         if subscription and is_active:
#             if subscription.expiry_date <= current_time:
#                 subscription.is_active = False
#                 subscription.save(update_fields=["is_active"])
#                 is_active = False

#         # --- Get Free Trial Info ---
#         try:
#             free_trial = FreeTrial.objects.get(user=user)
#             free_trial_subscription = free_trial.free_trial_subscription
#             days_remaining = free_trial.days_remaining
#             today_sessions_remaining = free_trial.today_sessions_remaining
#             today_next_session_time = (
#                 free_trial.today_next_session_time.strftime("%Y-%m-%d %H:%M:%S")
#                 if free_trial.today_next_session_time else None
#             )
#         except FreeTrial.DoesNotExist:
#             free_trial_subscription = None
#             days_remaining = None
#             today_sessions_remaining = None
#             today_next_session_time = None

#         # --- Return Response ---
#         return JsonResponse({
#             "status": "success",
#             "email": user.email,
#             "full_name": user.full_name,
#             "phone_number": user.phone_number,
#             "is_child_user": user.is_child_user,
#             "pin": user.pin,
#             "product_id": subscription.product_id if subscription else None,
#             "package_name": subscription.product_name if subscription else None,
#             "package_price": subscription.package_price if subscription else None,
#             "package_start_date": subscription.start_date.strftime("%Y-%m-%d") if subscription else None,
#             "package_end_date": subscription.expiry_date.strftime("%Y-%m-%d") if subscription else None,
#             "remaining_add_devices": subscription.remaining_add_devices if subscription else 0,
#             "is_active": is_active,
#             "free_trial_subscription": free_trial_subscription,
#             "days_remaining": days_remaining,
#             "today_sessions_remaining": today_sessions_remaining,
#             "today_next_session_time": today_next_session_time,
#         })

#     except Exception as e:
#         return JsonResponse({
#             "status": "failed",
#             "error": str(e)
#         })


@csrf_exempt
def get_monitoring_setting(request):
    if request.method == "POST":
        user_id = request.POST.get("user_id")

        if not user_id:
            return JsonResponse({"status": "failed", "error": "user_id is required"})

        try:
            user = CustomUser.objects.get(id=user_id)
        except CustomUser.DoesNotExist:
            return JsonResponse({"status": "failed", "error": "User not found"})

        try:
            setting = user.monitoring_setting.get()  # since 1-to-1-like relation
        except MonitoringSetting.DoesNotExist:
            return JsonResponse({"status": "failed", "error": "Monitoring setting not found for this user"})

        return JsonResponse({
            "status": "success",
            "default_setting": setting.default_setting,
            "video_pause_setting": setting.video_pause_setting,
            "hand_to_mouth_setting": setting.hand_to_mouth_setting,
        })

    return JsonResponse({"status": "failed", "error": "Only POST method allowed"})

@csrf_exempt
def cancel_subscription(request):
    if request.method != "POST":
        return JsonResponse({"status": "failed", "error": "Invalid request method"})

    user_id = request.POST.get("user_id")
    package_name = request.POST.get("package_name")

    if not user_id:
        return JsonResponse({"status": "failed", "error": "user_id is required"})

    try:
        user = CustomUser.objects.get(id=user_id)
    except CustomUser.DoesNotExist:
        return JsonResponse({"status": "failed", "error": "User not found"})

    try:
        # ✅ If it's a Free Trial cancellation
        if package_name == "Free Trial":
            try:
                free_trial = user.free_trial  # via related_name

                # Update free trial fields
                free_trial.status = "Cancelled"
                free_trial.free_trial_subscription = "used"
                free_trial.today_sessions_remaining = 0
                free_trial.today_next_session_time = None

                # days_remaining is a property, so we can’t directly set it,
                # but we can logically mark the trial as expired by adjusting the start date.
                free_trial.start_free_trial_date = timezone.now().date() - timezone.timedelta(days=free_trial.trial_days)

                free_trial.save(update_fields=[
                    "status",
                    "free_trial_subscription",
                    "today_sessions_remaining",
                    "today_next_session_time",
                    "start_free_trial_date",
                ])

                return JsonResponse({
                    "status": "success",
                    "message": "Free trial cancelled successfully",
                    "user_id": user.id,
                    "free_trial_status": free_trial.status,
                    "free_trial_subscription": free_trial.free_trial_subscription,
                    "days_remaining": 0,
                    "today_sessions_remaining": free_trial.today_sessions_remaining,
                    "today_next_session_time": None,
                })

            except FreeTrial.DoesNotExist:
                return JsonResponse({
                    "status": "failed",
                    "error": "Free trial record not found for this user",
                })

        # ✅ Otherwise handle paid subscription
        subscription = Subscription.objects.filter(user=user).order_by('-created_at').first()
        if not subscription:
            return JsonResponse({"status": "failed", "error": "No subscription found for this user"})

        subscription.is_active = False
        subscription.save(update_fields=["is_active"])

        return JsonResponse({
            "status": "success",
            "message": "Subscription cancelled successfully",
            "user_id": user.id,
            "subscription_id": subscription.id,
            "is_active": subscription.is_active,
        })

    except Exception as e:
        return JsonResponse({"status": "failed", "error": str(e)})
        
        

@csrf_exempt
def delete_all_users(request):
    if request.method == "POST":  # safer than GET to avoid accidental deletion
        try:
            deleted_count, _ = CustomUser.objects.all().delete()
            return JsonResponse({
                "status": "success",
                "deleted_users": deleted_count
            })
        except Exception as e:
            return JsonResponse({
                "status": "failed",
                "error": str(e)
            })
    else:
        return JsonResponse({
            "status": "failed",
            "error": "Invalid request method"
        })

# def validate_ios_receipt(receipt_data):
#     payload = {
#         "receipt-data": receipt_data,
#         "password": settings.APPLE_SHARED_SECRET,  # from App Store Connect
#         "exclude-old-transactions": True
#     }

#     response = requests.post(APPLE_PRODUCTION_URL, json=payload)
#     result = response.json()

#     # If receipt is from sandbox, retry
#     if result.get("status") == 21007:
#         response = requests.post(APPLE_SANDBOX_URL, json=payload)
#         result = response.json()

#     return result
def validate_ios_product_receipt(receipt_data):
    payload = {
        "receipt-data": receipt_data,
        "password": settings.APPLE_SHARED_SECRET,
        "exclude-old-transactions": True
    }

    response = requests.post(APPLE_PRODUCTION_URL, json=payload)
    result = response.json()

    # Sandbox fallback (status 21007)
    if result.get("status") == 21007:
        response = requests.post(APPLE_SANDBOX_URL, json=payload)
        result = response.json()

    return result


def build_play_service():
    """Build Google Play API client"""
    credentials = service_account.Credentials.from_service_account_file(
        settings.GOOGLE_CREDENTIALS_FILE,
        scopes=["https://www.googleapis.com/auth/androidpublisher"]
    )
    return build("androidpublisher", "v3", credentials=credentials)

def validate_android_receipt(package_name, product_id, purchase_token):
    """Validate Android one-time product purchase."""
    service = build_play_service()
    try:
        request = service.purchases().products().get(
            packageName=package_name,
            productId=product_id,
            token=purchase_token
        )
        print("Android Product Validation Request:", request)
        response = request.execute()
        response["_type"] = "product"
        print(":white_check_mark: Product validation success")
        return response
    except HttpError as e:
        print(f":x: Product validation failed: {e}")
        raise e
    except Exception as e:
        print(f":x: Unknown error during validation: {e}")
        raise e

@csrf_exempt
def validate_subscription(request):
    if request.method != "POST":
        return JsonResponse({"status": "failed", "error": "Invalid request"})

    platform = request.POST.get("platform")
    receipt = request.POST.get("receipt")
    user_id = request.POST.get("user_id")
    product_id = request.POST.get("product_id")
    package_name = request.POST.get("package_name")
    remaining_add_devices = request.POST.get("remaining_add_devices")
    package_price = request.POST.get("package_price")

    android_package = settings.ANDROID_PACKAGE_NAME

    # --- Validate inputs ---
    if not all([platform, receipt, user_id, product_id, package_name]):
        return JsonResponse({"status": "failed", "error": "Missing required fields"})
    

    try:
        user = CustomUser.objects.get(id=user_id)
    except CustomUser.DoesNotExist:
        return JsonResponse({"status": "failed", "error": "User not found"})
    
    pin = user.pin

    # ✅ Handle Free Trial
    if package_name == "Free Trial":
        today = timezone.now().date()
        FreeTrial.objects.filter(user=user).delete()

        free_trial = FreeTrial.objects.create(
            user=user,
            start_free_trial_date=today,
            free_trial_subscription=True,
            today_sessions_remaining=4,
            remaining_add_devices=remaining_add_devices,
            package_price=package_price,
        )

        return JsonResponse({
            "status": "success",
            "message": "Free trial started successfully.",
            "user_id": user.id,
            "package_name": package_name,
            "start_date": free_trial.start_free_trial_date.strftime("%Y-%m-%d"),
            "free_trial_subscription": free_trial.free_trial_subscription,
            "remaining_add_devices": free_trial.remaining_add_devices,
            "end_date": free_trial.end_free_trial_date.strftime("%Y-%m-%d"),
            "pin": pin,
        })

    # ✅ Android Validation
    if platform == "android":
        try:
            result = validate_android_receipt(
                package_name=android_package,
                product_id=product_id,
                purchase_token=receipt
            )

            if result.get("_type") != "product":
                return JsonResponse({"status": "failed", "error": "Invalid Android product response"})

            if "purchaseTimeMillis" not in result:
                return JsonResponse({"status": "failed", "error": "Missing purchase time"})

            start_date = timezone.make_aware(
                datetime.fromtimestamp(int(result["purchaseTimeMillis"]) / 1000),
                dt_timezone.utc
            )

            # ✅ Determine expiry
            if package_name in ["Family Yearly", "Basic Yearly"]:
                expiry_date = start_date + timedelta(days=365)
            else:
                expiry_date = start_date + timedelta(days=30)

            # ✅ Replace old subscription
            Subscription.objects.filter(user=user).delete()

            subscription = Subscription.objects.create(
                user=user,
                platform=platform,
                product_name=package_name,
                product_id=product_id,
                purchase_token=receipt,
                start_date=start_date,
                expiry_date=expiry_date,
                remaining_add_devices=remaining_add_devices,
                package_price=package_price,
                is_active=expiry_date > timezone.now(),
            )
            
            
            # ✅ AFTER subscription creation → create or update FreeTrial
            FreeTrial.objects.update_or_create(
                user=user,
                defaults={
                    "status": "Cancelled",
                    "free_trial_subscription": "used",
                    "today_sessions_remaining": 0,
                    "today_next_session_time": None,
                }
            )

            return JsonResponse({
                "status": "success",
                "subscription_id": subscription.id,
                "is_active": subscription.is_active,
                "start_date": subscription.start_date.isoformat(),
                "expiry_date": subscription.expiry_date.isoformat(),
                "package_name": package_name,
                "remaining_add_devices": remaining_add_devices,
                "pin": pin,
            })

        except HttpError as e:
            return JsonResponse({"status": "failed", "error": "Google API error", "details": str(e)})
        except Exception as e:
            return JsonResponse({"status": "failed", "error": str(e)})

    # ✅ iOS Validation
    # --- iOS Product Validation ---
    if platform == "ios":
        token = Subscription.objects.filter(purchase_token=receipt).first()
        if token:
            return JsonResponse({"status": "exist", "error": "Receipt has already exists."})
        try:
            result = validate_ios_product_receipt(receipt)

            if result.get("status") != 0:
                return JsonResponse({
                    "status": "failed",
                    "error": f"Apple validation failed with status {result.get('status')}"
                })

            receipt_data = result.get("receipt", {})
            in_app = receipt_data.get("in_app", [])

            if not in_app:
                return JsonResponse({"status": "failed", "error": "No valid iOS product found in receipt."})

            # Always get latest product entry
            latest = in_app[-1]

            # Extract dates
            purchase_ms = int(latest.get("purchase_date_ms"))
            start_date = timezone.make_aware(
                datetime.fromtimestamp(purchase_ms / 1000),
                dt_timezone.utc
            )

            # ✅ Determine expiry
            if package_name in ["Family Yearly", "Basic Yearly"]:
                expiry_date = start_date + timedelta(days=365)
            else:
                expiry_date = start_date + timedelta(days=30)

            # Remove old subscription
            Subscription.objects.filter(user=user).delete()

            subscription = Subscription.objects.create(
                user=user,
                platform="ios",
                product_id=product_id,
                product_name=package_name,
                purchase_token=receipt,
                start_date=start_date,
                expiry_date=expiry_date,
                package_price=package_price,
                is_active=expiry_date > timezone.now(),
                remaining_add_devices=remaining_add_devices,
            )
            
            # ✅ AFTER subscription creation → create or update FreeTrial
            FreeTrial.objects.update_or_create(
                user=user,
                defaults={
                    "status": "Cancelled",
                    "free_trial_subscription": "used",
                    "today_sessions_remaining": 0,
                    "today_next_session_time": None,
                }
            )

            return JsonResponse({
                "status": "success",
                "subscription_id": subscription.id,
                "is_active": subscription.is_active,
                "start_date": subscription.start_date.isoformat(),
                "expiry_date": subscription.expiry_date.isoformat(),
                "package_name": package_name,
                "remaining_add_devices": remaining_add_devices,
                "pin": pin,
            })

        except Exception as e:
            return JsonResponse({"status": "failed", "error": str(e)})
    return JsonResponse({"status": "failed", "error": "Invalid platform"})
# @csrf_exempt
# def validate_subscription(request):
#     if request.method != "POST":
#         return JsonResponse({"status": "failed", "error": "Invalid request"})
#     platform = request.POST.get("platform")
#     receipt = request.POST.get("receipt")
#     user_id = request.POST.get("user_id")
#     product_id = request.POST.get("product_id")
#     package_name = request.POST.get("package_name")
#     remaining_add_devices = request.POST.get("remaining_add_devices")
#     package_price = request.POST.get("package_price")
#     android_package = settings.ANDROID_PACKAGE_NAME
#     # --- Validate inputs ---
#     if not all([platform, receipt, user_id, product_id, package_name]):
#         return JsonResponse({"status": "failed", "error": "Missing required fields"})
#     try:
#         user = CustomUser.objects.get(id=user_id)
#     except CustomUser.DoesNotExist:
#         return JsonResponse({"status": "failed", "error": "User not found"})
#     # --- Handle Free Trial ---
#     if package_name == "Free Trial":
#         today = timezone.now().date()
#         FreeTrial.objects.filter(user=user).delete()
#         free_trial = FreeTrial.objects.create(
#             user=user,
#             start_free_trial_date=today,
#             free_trial_subscription=True,
#             today_sessions_remaining=4,
#             remaining_add_devices=remaining_add_devices,
#             package_price=package_price,
#         )
#         return JsonResponse({
#             "status": "success",
#             "message": "Free trial started successfully.",
#             "user_id": user.id,
#             "package_name": package_name,
#             "start_date": free_trial.start_free_trial_date.strftime("%Y-%m-%d"),
#             "free_trial_subscription": free_trial.free_trial_subscription,
#             "remaining_add_devices": free_trial.remaining_add_devices,
#             "end_date": free_trial.end_free_trial_date.strftime("%Y-%m-%d"),
#         })
#     # --- Android product validation ---
#     if platform == "android":
#         try:
#             result = validate_android_receipt(
#                 package_name=android_package,
#                 product_id=product_id,
#                 purchase_token=receipt
#             )

#             if result.get("_type") != "product":
#                 return JsonResponse({"status": "failed", "error": "Invalid Android product response"})
#             if "purchaseTimeMillis" not in result:
#                 return JsonResponse({"status": "failed", "error": "Missing purchase time"})

#             # Convert purchase time
#             start_date = timezone.make_aware(
#                 datetime.fromtimestamp(int(result["purchaseTimeMillis"]) / 1000),
#                 dt_timezone.utc
#             )

#             # ✅ Determine expiry based on package type
#             if package_name in ["Family Yearly", "Basic Yearly"]:
#                 expiry_date = start_date + timedelta(days=365)
#             elif package_name in ["Family Monthly", "Basic Monthly"]:
#                 expiry_date = start_date + timedelta(days=30)
#             else:
#                 # Default for other packages
#                 expiry_date = start_date + timedelta(days=30)

#             # Remove old subscriptions for this user
#             Subscription.objects.filter(user=user).delete()

#             # Create new subscription
#             subscription = Subscription.objects.create(
#                 user=user,
#                 platform=platform,
#                 product_id=product_id,
#                 product_name=package_name,
#                 purchase_token=receipt,
#                 start_date=start_date,
#                 expiry_date=expiry_date,
#                 package_price=package_price,
#                 is_active=expiry_date > timezone.now(),
#                 remaining_add_devices=remaining_add_devices,
#             )
#             return JsonResponse({
#                 "status": "success",
#                 "subscription_id": subscription.id,
#                 "is_active": subscription.is_active,
#                 "start_date": subscription.start_date.isoformat(),
#                 "expiry_date": subscription.expiry_date.isoformat(),
#                 "package_name": package_name,
#                 "remaining_add_devices": remaining_add_devices,
#             })
#         except HttpError as e:
#             return JsonResponse({"status": "failed", "error": "Google API error", "details": str(e)})
#         except Exception as e:
#             return JsonResponse({"status": "failed", "error": str(e)})
#     return JsonResponse({"status": "failed", "error": "Invalid platform"})

# @csrf_exempt
# def validate_subscription(request):
#     if request.method != "POST":
#         return JsonResponse({"status": "failed", "error": "Invalid request"})

#     platform = request.POST.get("platform")
#     receipt = request.POST.get("receipt")
#     user_id = request.POST.get("user_id")
#     product_id = request.POST.get("product_id")  # optional
#     package_name = request.POST.get("package_name")
#     remaining_add_devices = request.POST.get("remaining_add_devices")
#     package_price = request.POST.get("package_price")
#     android_package = settings.ANDROID_PACKAGE_NAME

#     if not platform or not receipt or not user_id or not package_name:
#         return JsonResponse({"status": "failed", "error": "Missing required fields"})

#     try:
#         user = CustomUser.objects.get(id=user_id)
#     except CustomUser.DoesNotExist:
#         return JsonResponse({"status": "failed", "error": "User not found"})

#     # Handle Free Trial separately
#     if package_name == "Free Trial":
#         today = timezone.now().date()
#         FreeTrial.objects.filter(user=user).delete()
#         free_trial = FreeTrial.objects.create(
#             user=user,
#             start_free_trial_date=today,
#             free_trial_subscription=True,
#             today_sessions_remaining=4,
#             remaining_add_devices=remaining_add_devices,
#             package_price=package_price,
#         )
#         return JsonResponse({
#             "status": "success",
#             "message": "Free trial started successfully.",
#             "user_id": user.id,
#             "package_name": package_name,
#             "start_date": free_trial.start_free_trial_date.strftime("%Y-%m-%d"),
#             "free_trial_subscription": free_trial.free_trial_subscription,
#             "remaining_add_devices": free_trial.remaining_add_devices,
#         })

#     try:
#         # --- iOS receipt validation ---
#         if platform == "ios":
#             result = validate_ios_receipt(receipt)
#             if result.get("status") != 0:
#                 return JsonResponse({"status": "failed", "error": "Invalid iOS receipt", "details": result})
#             receipt_info = result.get("latest_receipt_info", [])
#             if not receipt_info:
#                 return JsonResponse({"status": "failed", "error": "No subscription info in receipt"})
#             latest_info = receipt_info[-1]
#             product_id = latest_info["product_id"]
#             start_date = timezone.make_aware(
#                 datetime.fromtimestamp(int(latest_info["purchase_date_ms"]) / 1000),
#                 dt_timezone.utc
#             )
#             expiry_date = timezone.make_aware(
#                 datetime.fromtimestamp(int(latest_info["expires_date_ms"]) / 1000),
#                 dt_timezone.utc
#             )

#         # --- Android receipt validation ---
#         elif platform == "android":
#             result = validate_android_receipt(
#                 package_name=android_package,
#                 product_id=product_id,
#                 purchase_token=receipt
#             )
#             if result.get("_type") == "subscription":
#                 if "expiryTimeMillis" not in result:
#                     return JsonResponse(
#                         {"status": "failed", "error": "Invalid Android subscription", "details": result})
#                 product_id = product_id or result.get("subscriptionId")
#                 start_date = timezone.make_aware(
#                     datetime.fromtimestamp(int(result["startTimeMillis"]) / 1000),
#                     dt_timezone.utc
#                 )
#                 expiry_date = timezone.make_aware(
#                     datetime.fromtimestamp(int(result["expiryTimeMillis"]) / 1000),
#                     dt_timezone.utc
#                 )
#             elif result.get("_type") == "product":
#                 if "purchaseTimeMillis" not in result:
#                     return JsonResponse({"status": "failed", "error": "Invalid Android product", "details": result})
#                 product_id = product_id or result.get("productId")
#                 start_date = timezone.make_aware(
#                     datetime.fromtimestamp(int(result["purchaseTimeMillis"]) / 1000),
#                     dt_timezone.utc
#                 )
#                 expiry_date = start_date
#             else:
#                 return JsonResponse({"status": "failed", "error": "Unknown Android validation type"})
#         else:
#             return JsonResponse({"status": "failed", "error": "Invalid platform"})

#         today = timezone.now().date()
#         # Remove old subscriptions for this user
#         BasicMonthly.objects.filter(user=user).delete()
#         BasicYearly.objects.filter(user=user).delete()
#         FamilyMonthly.objects.filter(user=user).delete()
#         FamilyYearly.objects.filter(user=user).delete()

#         # Create new subscription object based on package_name
#         if package_name == "Basic Monthly":
#             BasicMonthly.objects.create(
#                 user=user,
#                 start_date=today,
#                 end_date=today + timedelta(days=30),
#                 remaining_add_devices=remaining_add_devices
#             )
#         elif package_name == "Basic Yearly":
#             BasicYearly.objects.create(
#                 user=user,
#                 start_date=today,
#                 end_date=today + timedelta(days=365),
#                 remaining_add_devices=remaining_add_devices
#             )
#         elif package_name == "Family Monthly":
#             FamilyMonthly.objects.create(
#                 user=user,
#                 start_date=today,
#                 end_date=today + timedelta(days=30),
#                 remaining_add_devices=remaining_add_devices
#             )
#         elif package_name == "Family Yearly":
#             FamilyYearly.objects.create(
#                 user=user,
#                 start_date=today,
#                 end_date=today + timedelta(days=365),
#                 remaining_add_devices=remaining_add_devices
#             )

#         # Remove old subscriptions for this user (Subscription table)
#         Subscription.objects.filter(user=user).delete()

#         # Save or update central Subscription model
#         subscription, created = Subscription.objects.update_or_create(
#             user=user,
#             platform=platform,
#             product_id=product_id,
#             package_price=package_price,
#             defaults={
#                 "purchase_token": receipt,
#                 "start_date": start_date,
#                 "expiry_date": expiry_date,
#                 "is_active": expiry_date > timezone.now(),
#             }
#         )

#         # --- NEW: Assign/cancel child subscriptions ---
#         child_users = CustomUser.objects.filter(phone_number=user.phone_number, is_child_user=True)
#         if package_name in ["Family Monthly", "Family Yearly"]:
#             # Assign family subscription to child users
#             for child in child_users:
#                 BasicMonthly.objects.filter(user=child).delete()
#                 BasicYearly.objects.filter(user=child).delete()
#                 FamilyMonthly.objects.filter(user=child).delete()
#                 FamilyYearly.objects.filter(user=child).delete()
#                 Subscription.objects.filter(user=child).delete()

#                 if package_name == "Family Monthly":
#                     FamilyMonthly.objects.create(
#                         user=child,
#                         start_date=today,
#                         end_date=today + timedelta(days=30),
#                         remaining_add_devices=remaining_add_devices
#                     )
#                 else:  # Family Yearly
#                     FamilyYearly.objects.create(
#                         user=child,
#                         start_date=today,
#                         end_date=today + timedelta(days=365),
#                         remaining_add_devices=remaining_add_devices
#                     )

#                 Subscription.objects.update_or_create(
#                     user=child,
#                     platform=platform,
#                     product_id=product_id,
#                     package_price=package_price,
#                     defaults={
#                         "purchase_token": receipt,
#                         "start_date": start_date,
#                         "expiry_date": expiry_date,
#                         "is_active": expiry_date > timezone.now(),
#                     }
#                 )
#         elif package_name in ["Basic Monthly", "Basic Yearly"]:
#             # Cancel all child subscriptions if parent switches to Basic plan
#             for child in child_users:
#                 for model in [BasicMonthly, BasicYearly, FamilyMonthly, FamilyYearly]:
#                     try:
#                         sub = model.objects.get(user=child)
#                         sub.status = "Cancelled"
#                         sub.save(update_fields=["status"])
#                     except model.DoesNotExist:
#                         pass
#                 Subscription.objects.filter(user=child).update(is_active=False)

#         return JsonResponse({
#             "status": "success",
#             "subscription_id": subscription.id,
#             "is_active": subscription.is_active,
#             "start_date": subscription.start_date.isoformat(),
#             "expiry_date": subscription.expiry_date.isoformat(),
#             "package_name": package_name,
#             "remaining_add_devices": remaining_add_devices,
#         })

#     except HttpError as e:
#         return JsonResponse({"status": "failed", "error": "Google API error", "details": str(e)})
#     except Exception as e:
#         return JsonResponse({"status": "failed", "error": str(e)})

def build_play_service():
    """Build Google Play API client"""
    credentials = service_account.Credentials.from_service_account_file(
        settings.GOOGLE_CREDENTIALS_FILE,
        scopes=["https://www.googleapis.com/auth/androidpublisher"]
    )
    return build("androidpublisher", "v3", credentials=credentials)

def validate_android_receipt2(package_name, product_id, purchase_token):
    """Validate Android purchase/subscription dynamically"""
    service = build_play_service()

    try:
        # Subscription check
        request = service.purchases().subscriptions().get(
            packageName=package_name,
            subscriptionId=product_id,
            token=purchase_token
        )
        response = request.execute()
        response["_type"] = "subscription"
        return response
    except HttpError as e:
        # If not a subscription, try product
        if e.resp.status in [400, 404]:
            request = service.purchases().products().get(
                packageName=package_name,
                productId=product_id,
                token=purchase_token
            )
            response = request.execute()
            response["_type"] = "product"
            return response
        raise e

# -------------------------------
# ✅ Helper function
# -------------------------------

def validate_ios_receipt2(receipt_data):
    payload = {
        "receipt-data": receipt_data,
        "password": settings.APPLE_SHARED_SECRET,  # from App Store Connect
        "exclude-old-transactions": True
    }

    response = requests.post(APPLE_PRODUCTION_URL, json=payload)
    result = response.json()

    # If receipt is from sandbox, retry
    if result.get("status") == 21007:
        response = requests.post(APPLE_SANDBOX_URL, json=payload)
        result = response.json()

    return result

def refresh_subscription_status(user):
    """
    Refresh subscription status for a given user by calling Google/Apple APIs.
    Returns: dict {status, is_active, expiry_date}
    """
    try:
        subscription = (
            Subscription.objects.filter(user=user).order_by("-expiry_date").first()
        )
        if not subscription:
            return {"status": "success", "is_active": False, "expiry_date": None}

        expiry_date = None
        is_active = False

        # --- ANDROID ---
        if subscription.platform == "android":
            result = validate_android_receipt2(
                package_name=settings.ANDROID_PACKAGE_NAME,
                product_id=subscription.product_id,
                purchase_token=subscription.purchase_token,
            )

            if result.get("_type") == "subscription":
                expiry_date = datetime.fromtimestamp(
                    int(result["expiryTimeMillis"]) / 1000, tz=dt_timezone.utc
                )
                is_active = expiry_date > timezone.now()

            elif result.get("_type") == "product":
                expiry_date = datetime.fromtimestamp(
                    int(result["purchaseTimeMillis"]) / 1000, tz=dt_timezone.utc
                )
                is_active = True

            else:
                return {"status": "failed", "error": "Unknown validation type"}

        # --- iOS ---
        elif subscription.platform == "ios":
            if not subscription.purchase_token:
                return {"status": "failed", "error": "Missing iOS receipt data"}

            result = validate_ios_receipt2(subscription.purchase_token)

            if result.get("status") != 0:
                return {"status": "failed", "error": f"Apple error {result.get('status')}"}

            latest_receipt_info = result.get("latest_receipt_info", [])
            if latest_receipt_info:
                last_txn = latest_receipt_info[-1]
                expiry_ms = int(last_txn.get("expires_date_ms"))
                expiry_date = datetime.fromtimestamp(expiry_ms / 1000, tz=dt_timezone.utc)
                is_active = expiry_date > timezone.now()
            else:
                return {"status": "failed", "error": "No receipt info found"}

        else:
            return {"status": "failed", "error": "Unsupported platform"}

        # --- Save updated status to DB ---
        subscription.expiry_date = expiry_date
        subscription.is_active = is_active
        subscription.save(update_fields=["expiry_date", "is_active"])

        return {
            "status": "success",
            "is_active": is_active,
            "expiry_date": expiry_date.isoformat() if expiry_date else None,
        }

    except HttpError as e:
        return {"status": "failed", "error": "Google API error", "details": str(e)}
    except Exception as e:
        return {"status": "failed", "error": str(e)}

# -------------------------------
# ✅ API View (uses helper).
# -------------------------------
@csrf_exempt
def check_subscription_status(request):
    """
    API endpoint for frontend to check subscription status.
    Input: user_id (POST)
    """
    if request.method != "POST":
        return JsonResponse({"status": "failed", "error": "Invalid request"})

    user_id = request.POST.get("user_id")
    if not user_id:
        return JsonResponse({"status": "failed", "error": "Missing user_id"})

    try:
        user = CustomUser.objects.get(id=user_id)
    except CustomUser.DoesNotExist:
        return JsonResponse({"status": "failed", "error": "User not found"})

    result = refresh_subscription_status(user)
    return JsonResponse(result)

@csrf_exempt
def check_subscription(request):
    if request.method != "POST":
        return JsonResponse({"status": "failed", "error": "Invalid request"})

    user_id = request.POST.get("user_id")
    status_flag = request.POST.get("status")  # "true" or "false"
    raw_tokens = request.POST.getlist("purchase_tokens[]")  # ✅ receive tokens array from frontend
    
    # Clean tokens array
    purchase_tokens = []
    for token in raw_tokens:
        purchase_tokens.extend([t.strip() for t in token.split(",") if t.strip()])

    if not user_id:
        return JsonResponse({"status": "failed", "error": "user_id is required"})

    try:
        user = CustomUser.objects.get(id=user_id)
    except CustomUser.DoesNotExist:
        return JsonResponse({"status": "failed", "error": "User not found"})

    # --- Default state ---
    is_active = False

    # --- For child users ---
    if user.is_child_user:
        parent_user = CustomUser.objects.filter(phone_number=user.phone_number, is_child_user=False).first()
        if parent_user:
            refresh_data = refresh_subscription_status(parent_user)
            parent_basic_monthly = hasattr(parent_user, "basic_monthly")
            parent_basic_yearly = hasattr(parent_user, "basic_yearly")

            if parent_basic_monthly or parent_basic_yearly:
                is_active = False
            elif refresh_data.get("status") != "failed":
                is_active = refresh_data.get("is_active", False)

    # --- For non-child users ---
    else:
        if status_flag == "false":
            # Refresh subscription data and determine active state
            refresh_data = refresh_subscription_status(user)
            print("refresh_data:", refresh_data)
            is_active = (
                refresh_data.get("is_active", False)
                if refresh_data.get("status") != "failed"
                else False
            )

        else:
            # Check if any purchase token matches user's subscriptions
            match_found = Subscription.objects.filter(
                user=user, purchase_token__in=purchase_tokens
            ).exists() if purchase_tokens else False

            if not match_found:
                refresh_data = refresh_subscription_status(user)
                is_active = (
                    True if refresh_data.get("status") != "failed" else False
                )
            else:
                is_active = True  # Match found → keep active

        # Update latest subscription record in DB
        latest_sub = Subscription.objects.filter(user=user).order_by("-created_at").first()
        if latest_sub:
            latest_sub.is_active = is_active
            latest_sub.save(update_fields=["is_active"])

    # ✅ Return JSON response
    return JsonResponse({
        "status": "success",
        "is_active": is_active
    })

@csrf_exempt
def delete_child_user_api(request):
    """
    Delete a child user and restore subscription remaining_add_devices.
    """
    if request.method != "POST":
        return JsonResponse({"status": "failed", "error": "Invalid request method. Use POST."})

    child_user_id = request.POST.get("user_id")

    if not child_user_id:
        return JsonResponse({"status": "failed", "error": "Child user ID is required."})

    try:
        # ✅ Fetch child user
        child_user = get_object_or_404(CustomUser, id=child_user_id, is_child_user=True)

        # ✅ Fetch AddNewDevice entry linked to child
        device_entry = AddNewDevice.objects.filter(email=child_user.email).first()

        parent_user = device_entry.user if device_entry else None

        # ✅ Find active Family subscription in Subscription table
        subscription = Subscription.objects.filter(
            user=parent_user,
            is_active=True,
            product_name__in=["Family Monthly", "Family Yearly"],
        ).order_by("-created_at").first()

        # ✅ Delete child CustomUser and AddNewDevice
        child_user.delete()
        if device_entry:
            device_entry.delete()

        # ✅ Restore device slot
        if subscription:
            subscription.remaining_add_devices += 1
            subscription.save(update_fields=["remaining_add_devices"])

        return JsonResponse({
            "status": "success",
            "message": "Child user deleted successfully and device slot restored.",
        })

    except CustomUser.DoesNotExist:
        return JsonResponse({"status": "failed", "error": "Child user not found."})

    except Exception as e:
        return JsonResponse({"status": "failed", "error": str(e)})


@csrf_exempt
def get_child_users_api(request):
    """
    API to get all child users of a parent user.
    Expects: GET with `user_id`
    Returns: List of child users and their details.
    """
    parent_user_id = request.GET.get("user_id")

    if not parent_user_id:
        return JsonResponse({"status": "failed", "error": "Parent user ID is required."})

    try:
        parent_user = get_object_or_404(CustomUser, id=parent_user_id)

        # Get all child devices linked to this parent
        child_devices = AddNewDevice.objects.filter(user=parent_user).order_by("-created_at")

        # Build response data
        data = []
        for device in child_devices:
            # Fetch matching child user if exists
            child_user = CustomUser.objects.filter(email=device.email, is_child_user=True).first()

            data.append({
                "id": child_user.id if child_user else None,
                # "device_id": device.id,
                "first_name": device.first_name,
                "last_name": device.last_name,
                "email": device.email,
                "created_at": device.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                "is_verified": child_user.is_verified if child_user else False,
                "last_login": (
                    child_user.last_login.strftime("%Y-%m-%d %H:%M:%S")
                    if child_user and child_user.last_login else None
                ),
            })

        return JsonResponse({
            "status": "success",
            "parent_user": parent_user.email,
            "total_children": len(data),
            "children": data
        })

    except Exception as e:
        return JsonResponse({"status": "failed", "error": str(e)})
    
    
    
# @csrf_exempt
# def delete_user_account(request):
#     if request.method != "POST":
#         return JsonResponse({"status": "failed", "error": "Invalid request method"})

#     user_id = request.POST.get("user_id")
#     email = request.POST.get("email")

#     if not user_id:
#         return JsonResponse({"status": "failed", "error": "user_id is required"})

#     try:
#         user = CustomUser.objects.get(id=user_id)
#     except CustomUser.DoesNotExist:
#         return JsonResponse({"status": "failed", "error": "User not found"})
    
#     AddNewDevice.objects.filter(email=email).delete()  # Delete linked AddNewDevice entry if exists

#     user.delete()  #  Parent + child accounts + AddNewDevice all deleted via cascade

#     return JsonResponse({
#         "status": "success",
#         "message": "User account and all child linked devices deleted successfully"
#     })

@csrf_exempt
def delete_user_account(request):
    if request.method != "POST":
        return JsonResponse({"status": "failed", "error": "Invalid request method"})

    user_id = request.POST.get("user_id")
    email = request.POST.get("email")

    if not user_id:
        return JsonResponse({"status": "failed", "error": "user_id is required"})

    try:
        user = CustomUser.objects.get(id=user_id)
    except CustomUser.DoesNotExist:
        return JsonResponse({"status": "failed", "error": "User not found"})

    # 🔎 Find device entries linked by email
    device_qs = AddNewDevice.objects.filter(email=email)
    device_entry = device_qs.first()

    parent_user = device_entry.user if device_entry else None

    # 🔎 Find active Family subscription of parent
    subscription = None
    if parent_user:
        subscription = Subscription.objects.filter(
            user=parent_user,
            is_active=True,
            product_name__in=["Family Monthly", "Family Yearly"],
        ).order_by("-created_at").first()

    # 🗑️ Delete device entries
    deleted_devices = device_qs.delete()
    print("🗑️ Devices deleted:", deleted_devices)

    # 🗑️ Delete user (cascade will remove FK-linked devices)
    user.delete()
    print("🗑️ User deleted:", user_id)

    # 🔄 Restore remaining_add_devices
    if subscription:
        subscription.remaining_add_devices += 1
        subscription.save(update_fields=["remaining_add_devices"])
        print("🔄 Device slot restored for subscription:", subscription.id)

    return JsonResponse({
        "status": "success",
        "message": "User deleted and subscription device slot restored successfully"
    })





# old code
# @csrf_exempt
# def logout_view(request):
#     if request.user.is_authenticated:
#         logout(request)
#         return JsonResponse({"message": "Logged out successfully.", "status": "success"})
#     else:
#         return JsonResponse({"error": "User is not logged in.", "status": "failed"})

############################################################################
# def refresh_subscription_status(user):
#     """
#     Refresh subscription status for a given user by calling Google API.
#     Returns: dict {status, is_active, expiry_date}
#     """
#     try:
#         subscription = Subscription.objects.filter(user=user).order_by("-expiry_date").first()
#         if not subscription:
#             return {"status": "success", "is_active": False, "expiry_date": None}

#         if subscription.platform == "android":
#             result = validate_android_receipt2(
#                 package_name=settings.ANDROID_PACKAGE_NAME,
#                 product_id=subscription.product_id,
#                 purchase_token=subscription.purchase_token
#             )

#             if result.get("_type") == "subscription":
#                 expiry_date = datetime.fromtimestamp(
#                     int(result["expiryTimeMillis"]) / 1000, tz=dt_timezone.utc
#                 )
#                 is_active = expiry_date > timezone.now()

#             elif result.get("_type") == "product":
#                 expiry_date = datetime.fromtimestamp(
#                     int(result["purchaseTimeMillis"]) / 1000, tz=dt_timezone.utc
#                 )
#                 is_active = True

#             else:
#                 return {"status": "failed", "error": "Unknown validation type"}

#         else:
#             return {"status": "failed", "error": "Only Android handled here"}

#         # Save updated status to DB
#         subscription.expiry_date = expiry_date
#         subscription.is_active = is_active
#         subscription.save(update_fields=["expiry_date", "is_active"])

#         return {
#             "status": "success",
#             "is_active": is_active,
#             "expiry_date": expiry_date.isoformat()
#         }

#     except HttpError as e:
#         return {"status": "failed", "error": "Google API error", "details": str(e)}
#     except Exception as e:
#         return {"status": "failed", "error": str(e)}

####################################################################### @csrf_exempt
# def delete_child_user_api(request):
#     """
#     API endpoint to delete a child user and their AddNewDevice entry.
#     Expects JSON or form data: { "child_user_id": <id> }
#     """
#     if request.method != "POST":
#         return JsonResponse({"status":"failed" , "error": "Invalid request method. Use POST."})

#     child_user_id = request.POST.get("child_user_id")

#     if not child_user_id:
#         return JsonResponse({"status":"failed" , "error": "Child user ID is required."})

#     try:
#         # Find the child CustomUser
#         child_user = get_object_or_404(CustomUser, id=child_user_id, is_child_user=True)

#         # Ensure that the logged-in user is the parent
#         # parent_user = request.user
#         device_entry = AddNewDevice.objects.filter(email=child_user.email).first()

#         # if not device_entry:
#         #     return JsonResponse({"status":"failed" , "error": "You do not have permission to delete this child user."})

#         # Delete both
#         child_user.delete()
#         device_entry.delete()

#         return JsonResponse({"status":"success", "message": "Child user deleted successfully."})

#     except CustomUser.DoesNotExist:
#         return JsonResponse({"status":"failed", "error": "Child user not found."})

#     except Exception as e:
#         return JsonResponse({"status":"failed", "error": str(e)})

##################################################################################### # Example SMS function (replace with Twilio or other API)
# def send_sms(phone_number, otp):
#     # Integrate your SMS gateway here
#     print(f"Sending OTP {otp} to phone number {phone_number}")
#     return True

# @csrf_exempt
# def send_verification_otp(request):
#     if request.method == "POST":
#         method = request.POST.get("method")  # "email" or "phone"
#         value = request.POST.get("value")

#         if not method or not value:
#             return JsonResponse({"status": "failed", "message": "method and value are required"})

#         # Find user
#         try:
#             if method == "email":
#                 user = CustomUser.objects.get(email=value)
#             elif method == "phone":
#                 user = CustomUser.objects.get(phone_number=value)
#             else:
#                 return JsonResponse({"status": "failed", "message": "Invalid method"})
#         except CustomUser.DoesNotExist:
#             return JsonResponse({"status": "failed", "message": "User not found"})

#         # Generate OTP
#         otp = str(random.randint(1000, 9999))
#         user.otp = otp
#         user.otp_created_at = now()
#         user.save()

#         # Send OTP
#         if method == "email":
#             send_mail(
#                 subject="Your Verification OTP",
#                 message=f"Your OTP is {otp}. It will expire in 30 minutes.",
#                 from_email="noreply@yourapp.com",
#                 recipient_list=[value],
#                 fail_silently=False
#             )
#         elif method == "phone":
#             send_sms(value, otp)

#         return JsonResponse({"status": "success", "message": f"OTP sent to {method}", "otp": otp})

#     return JsonResponse({"status": "failed", "message": "Only POST method allowed"})

#######################################################################################


# @csrf_exempt
# def validate_subscription(request):
#     if request.method != "POST":
#         return JsonResponse({"status": "failed", "error": "Invalid request"})

#     platform = request.POST.get("platform")
#     receipt = request.POST.get("receipt")
#     user_id = request.POST.get("user_id")
#     product_id = request.POST.get("product_id")  # optional
#     package_name = request.POST.get("package_name")
#     remaining_add_devices = request.POST.get("remaining_add_devices")
#     android_package = settings.ANDROID_PACKAGE_NAME

#     if not platform or not receipt or not user_id or not package_name:
#         return JsonResponse({"status": "failed", "error": "Missing required fields"})

#     try:
#         user = CustomUser.objects.get(id=user_id)
#     except CustomUser.DoesNotExist:
#         return JsonResponse({"status": "failed", "error": "User not found"})

#     # Handle Free Trial separately
#     if package_name == "Free Trial":
#         today = timezone.now().date()
#         FreeTrial.objects.filter(user=user).delete()
#         free_trial = FreeTrial.objects.create(
#             user=user,
#             start_free_trial_date=today,
#             free_trial_subscription=True,
#             today_sessions_remaining=4,
#             remaining_add_devices=remaining_add_devices
#         )
#         return JsonResponse({
#             "status": "success",
#             "message": "Free trial started successfully.",
#             "user_id": user.id,
#             "package_name": package_name,
#             "start_date": free_trial.start_free_trial_date.strftime("%Y-%m-%d"),
#             "free_trial_subscription": free_trial.free_trial_subscription,
#             "remaining_add_devices": free_trial.remaining_add_devices,
#         })

#     try:
#         # --- iOS receipt validation ---
#         if platform == "ios":
#             result = validate_ios_receipt(receipt)
#             if result.get("status") != 0:
#                 return JsonResponse({"status": "failed", "error": "Invalid iOS receipt", "details": result})
#             receipt_info = result.get("latest_receipt_info", [])
#             if not receipt_info:
#                 return JsonResponse({"status": "failed", "error": "No subscription info in receipt"})
#             latest_info = receipt_info[-1]
#             product_id = latest_info["product_id"]
#             start_date = timezone.make_aware(
#                 datetime.fromtimestamp(int(latest_info["purchase_date_ms"]) / 1000),
#                 dt_timezone.utc
#             )
#             expiry_date = timezone.make_aware(
#                 datetime.fromtimestamp(int(latest_info["expires_date_ms"]) / 1000),
#                 dt_timezone.utc
#             )

#         # --- Android receipt validation ---
#         elif platform == "android":
#             result = validate_android_receipt(
#                 package_name=android_package,
#                 product_id=product_id,
#                 purchase_token=receipt
#             )
#             if result.get("_type") == "subscription":
#                 if "expiryTimeMillis" not in result:
#                     return JsonResponse(
#                         {"status": "failed", "error": "Invalid Android subscription", "details": result})
#                 product_id = product_id or result.get("subscriptionId")
#                 start_date = timezone.make_aware(
#                     datetime.fromtimestamp(int(result["startTimeMillis"]) / 1000),
#                     dt_timezone.utc
#                 )
#                 expiry_date = timezone.make_aware(
#                     datetime.fromtimestamp(int(result["expiryTimeMillis"]) / 1000),
#                     dt_timezone.utc
#                 )
#             elif result.get("_type") == "product":
#                 if "purchaseTimeMillis" not in result:
#                     return JsonResponse({"status": "failed", "error": "Invalid Android product", "details": result})
#                 product_id = product_id or result.get("productId")
#                 start_date = timezone.make_aware(
#                     datetime.fromtimestamp(int(result["purchaseTimeMillis"]) / 1000),
#                     dt_timezone.utc
#                 )
#                 expiry_date = start_date
#             else:
#                 return JsonResponse({"status": "failed", "error": "Unknown Android validation type"})
#         else:
#             return JsonResponse({"status": "failed", "error": "Invalid platform"})

#         today = timezone.now().date()
#         # Remove old subscriptions for this user
#         BasicMonthly.objects.filter(user=user).delete()
#         BasicYearly.objects.filter(user=user).delete()
#         FamilyMonthly.objects.filter(user=user).delete()
#         FamilyYearly.objects.filter(user=user).delete()

#         # Create new subscription object based on package_name
#         if package_name == "Basic Monthly":
#             BasicMonthly.objects.create(
#                 user=user,
#                 start_date=today,
#                 end_date=today + timedelta(days=30),
#                 remaining_add_devices=remaining_add_devices
#             )
#         elif package_name == "Basic Yearly":
#             BasicYearly.objects.create(
#                 user=user,
#                 start_date=today,
#                 end_date=today + timedelta(days=365),
#                 remaining_add_devices=remaining_add_devices
#             )
#         elif package_name == "Family Monthly":
#             FamilyMonthly.objects.create(
#                 user=user,
#                 start_date=today,
#                 end_date=today + timedelta(days=30),
#                 remaining_add_devices=remaining_add_devices
#             )
#         elif package_name == "Family Yearly":
#             FamilyYearly.objects.create(
#                 user=user,
#                 start_date=today,
#                 end_date=today + timedelta(days=365),
#                 remaining_add_devices=remaining_add_devices
#             )

#         # Remove old subscriptions for this user (Subscription table)
#         Subscription.objects.filter(user=user).delete()

#         # Save or update central Subscription model
#         subscription, created = Subscription.objects.update_or_create(
#             user=user,
#             platform=platform,
#             product_id=product_id,
#             defaults={
#                 "purchase_token": receipt,
#                 "start_date": start_date,
#                 "expiry_date": expiry_date,
#                 "is_active": expiry_date > timezone.now(),
#             }
#         )

#         # --- NEW: Assign family subscription to child users ---
#         if package_name in ["Family Monthly", "Family Yearly"]:
#             # Find all child users for this parent (same phone number, is_child_user=True)
#             child_users = CustomUser.objects.filter(phone_number=user.phone_number, is_child_user=True)
#             for child in child_users:
#                 # Remove old subscriptions for child
#                 BasicMonthly.objects.filter(user=child).delete()
#                 BasicYearly.objects.filter(user=child).delete()
#                 FamilyMonthly.objects.filter(user=child).delete()
#                 FamilyYearly.objects.filter(user=child).delete()
#                 Subscription.objects.filter(user=child).delete()

#                 # Assign same family subscription to child
#                 if package_name == "Family Monthly":
#                     FamilyMonthly.objects.create(
#                         user=child,
#                         start_date=today,
#                         end_date=today + timedelta(days=30),
#                         remaining_add_devices=remaining_add_devices
#                     )
#                 else:  # Family Yearly
#                     FamilyYearly.objects.create(
#                         user=child,
#                         start_date=today,
#                         end_date=today + timedelta(days=365),
#                         remaining_add_devices=remaining_add_devices
#                     )

#                 # Update child subscription table
#                 Subscription.objects.update_or_create(
#                     user=child,
#                     platform=platform,
#                     product_id=product_id,
#                     defaults={
#                         "purchase_token": receipt,
#                         "start_date": start_date,
#                         "expiry_date": expiry_date,
#                         "is_active": expiry_date > timezone.now(),
#                     }
#                 )

#         return JsonResponse({
#             "status": "success",
#             "subscription_id": subscription.id,
#             "is_active": subscription.is_active,
#             "start_date": subscription.start_date.isoformat(),
#             "expiry_date": subscription.expiry_date.isoformat(),
#             "package_name": package_name,
#             "remaining_add_devices": remaining_add_devices,
#         })

#     except HttpError as e:
#         return JsonResponse({"status": "failed", "error": "Google API error", "details": str(e)})
#     except Exception as e:
#         return JsonResponse({"status": "failed", "error": str(e)})

# @csrf_exempt
# def validate_subscription(request):
#     if request.method != "POST":
#         return JsonResponse({"status": "failed", "error": "Invalid request"})

#     platform = request.POST.get("platform")
#     receipt = request.POST.get("receipt")
#     user_id = request.POST.get("user_id")
#     product_id = request.POST.get("product_id")  
#     package_name = request.POST.get("package_name")
#     remaining_add_devices = request.POST.get("remaining_add_devices")
#     android_package = settings.ANDROID_PACKAGE_NAME

#     if not platform or not receipt or not user_id or not package_name:
#         return JsonResponse({"status": "failed", "error": "Missing required fields"})

#     try:
#         user = CustomUser.objects.get(id=user_id)
#     except CustomUser.DoesNotExist:
#         return JsonResponse({"status": "failed", "error": "User not found"})

#     # --- Free Trial flow ---
#     if package_name == "Free Trial":
#         today = timezone.now().date()
#         FreeTrial.objects.filter(user=user).delete()
#         free_trial = FreeTrial.objects.create(
#             user=user,
#             start_free_trial_date=today,
#             free_trial_subscription=True,
#             today_sessions_remaining=4,
#             remaining_add_devices=remaining_add_devices
#         )
#         return JsonResponse({
#             "status": "success",
#             "message": "Free trial started successfully.",
#             "user_id": user.id,
#             "package_name": package_name,
#             "start_date": free_trial.start_free_trial_date.strftime("%Y-%m-%d"),
#             "free_trial_subscription": free_trial.free_trial_subscription,
#             "remaining_add_devices": free_trial.remaining_add_devices,
#         })

#     try:
#         # --- validate receipts (same as your existing code) ---
#         if platform == "ios":
#             result = validate_ios_receipt(receipt)
#             if result.get("status") != 0:
#                 return JsonResponse({"status": "failed", "error": "Invalid iOS receipt", "details": result})
#             receipt_info = result.get("latest_receipt_info", [])
#             if not receipt_info:
#                 return JsonResponse({"status": "failed", "error": "No subscription info in receipt"})
#             latest_info = receipt_info[-1]
#             product_id = latest_info["product_id"]
#             start_date = timezone.make_aware(
#                 datetime.fromtimestamp(int(latest_info["purchase_date_ms"]) / 1000),
#                 dt_timezone.utc
#             )
#             expiry_date = timezone.make_aware(
#                 datetime.fromtimestamp(int(latest_info["expires_date_ms"]) / 1000),
#                 dt_timezone.utc
#             )

#         elif platform == "android":
#             result = validate_android_receipt(
#                 package_name=android_package,
#                 product_id=product_id,
#                 purchase_token=receipt
#             )
#             if result.get("_type") == "subscription":
#                 if "expiryTimeMillis" not in result:
#                     return JsonResponse({"status": "failed", "error": "Invalid Android subscription", "details": result})
#                 product_id = product_id or result.get("subscriptionId")
#                 start_date = timezone.make_aware(
#                     datetime.fromtimestamp(int(result["startTimeMillis"]) / 1000),
#                     dt_timezone.utc
#                 )
#                 expiry_date = timezone.make_aware(
#                     datetime.fromtimestamp(int(result["expiryTimeMillis"]) / 1000),
#                     dt_timezone.utc
#                 )
#             elif result.get("_type") == "product":
#                 if "purchaseTimeMillis" not in result:
#                     return JsonResponse({"status": "failed", "error": "Invalid Android product", "details": result})
#                 product_id = product_id or result.get("productId")
#                 start_date = timezone.make_aware(
#                     datetime.fromtimestamp(int(result["purchaseTimeMillis"]) / 1000),
#                     dt_timezone.utc
#                 )
#                 expiry_date = start_date
#             else:
#                 return JsonResponse({"status": "failed", "error": "Unknown Android validation type"})
#         else:
#             return JsonResponse({"status": "failed", "error": "Invalid platform"})

#         # --- reset old subscriptions for parent ---
#         BasicMonthly.objects.filter(user=user).delete()
#         BasicYearly.objects.filter(user=user).delete()
#         FamilyMonthly.objects.filter(user=user).delete()
#         FamilyYearly.objects.filter(user=user).delete()

#         today = timezone.now().date()
#         sub_model = None
#         if package_name == "Basic Monthly":
#             sub_model = BasicMonthly.objects.create(
#                 user=user, start_date=today, end_date=today + timedelta(days=30),
#                 remaining_add_devices=remaining_add_devices
#             )
#         elif package_name == "Basic Yearly":
#             sub_model = BasicYearly.objects.create(
#                 user=user, start_date=today, end_date=today + timedelta(days=365),
#                 remaining_add_devices=remaining_add_devices
#             )
#         elif package_name == "Family Monthly":
#             sub_model = FamilyMonthly.objects.create(
#                 user=user, start_date=today, end_date=today + timedelta(days=30),
#                 remaining_add_devices=remaining_add_devices
#             )
#         elif package_name == "Family Yearly":
#             sub_model = FamilyYearly.objects.create(
#                 user=user, start_date=today, end_date=today + timedelta(days=365),
#                 remaining_add_devices=remaining_add_devices
#             )

#         # --- update central subscription table ---
#         Subscription.objects.filter(user=user).delete()
#         subscription, created = Subscription.objects.update_or_create(
#             user=user,
#             platform=platform,
#             product_id=product_id,
#             defaults={
#                 "purchase_token": receipt,
#                 "start_date": start_date,
#                 "expiry_date": expiry_date,
#                 "is_active": expiry_date > timezone.now(),
#             }
#         )

#         #  NEW: apply subscription to children if Family plan
#         if package_name in ["Family Monthly", "Family Yearly"]:
#             child_users = CustomUser.objects.filter(parent=user, is_child_user=True)
#             for child in child_users:
#                 # Delete old child subs
#                 BasicMonthly.objects.filter(user=child).delete()
#                 BasicYearly.objects.filter(user=child).delete()
#                 FamilyMonthly.objects.filter(user=child).delete()
#                 FamilyYearly.objects.filter(user=child).delete()

#                 # Assign same family subscription to child
#                 if package_name == "Family Monthly":
#                     FamilyMonthly.objects.create(
#                         user=child, start_date=today, end_date=today + timedelta(days=30),
#                         remaining_add_devices=remaining_add_devices
#                     )
#                 else:  # Family Yearly
#                     FamilyYearly.objects.create(
#                         user=child, start_date=today, end_date=today + timedelta(days=365),
#                         remaining_add_devices=remaining_add_devices
#                     )

#                 # Update child subscription table
#                 Subscription.objects.filter(user=child).delete()
#                 Subscription.objects.update_or_create(
#                     user=child,
#                     platform=platform,
#                     product_id=product_id,
#                     defaults={
#                         "purchase_token": receipt,
#                         "start_date": start_date,
#                         "expiry_date": expiry_date,
#                         "is_active": expiry_date > timezone.now(),
#                     }
#                 )

#         return JsonResponse({
#             "status": "success",
#             "subscription_id": subscription.id,
#             "is_active": subscription.is_active,
#             "start_date": subscription.start_date.isoformat(),
#             "expiry_date": subscription.expiry_date.isoformat(),
#             "package_name": package_name,
#             "remaining_add_devices": remaining_add_devices,
#         })

#     except HttpError as e:
#         return JsonResponse({"status": "failed", "error": "Google API error", "details": str(e)})
#     except Exception as e:
#         return JsonResponse({"status": "failed", "error": str(e)})


# @csrf_exempt
# def validate_subscription(request):
#     if request.method != "POST":
#         return JsonResponse({"status": "failed", "error": "Invalid request"})

#     platform = request.POST.get("platform")
#     receipt = request.POST.get("receipt")
#     user_id = request.POST.get("user_id")
#     product_id = request.POST.get("product_id")  # optional
#     package_name = request.POST.get("package_name")
#     remaining_add_devices = request.POST.get("remaining_add_devices")
#     android_package = settings.ANDROID_PACKAGE_NAME

#     if not platform or not receipt or not user_id or not package_name:
#         return JsonResponse({"status": "failed", "error": "Missing required fields"})

#     try:
#         user = CustomUser.objects.get(id=user_id)
#     except CustomUser.DoesNotExist:
#         return JsonResponse({"status": "failed", "error": "User not found"})

#     # Handle Free Trial separately
#     if package_name == "Free Trial":
#         today = timezone.now().date()
#         # Remove previous free trial for this user
#         FreeTrial.objects.filter(user=user).delete()
#         free_trial = FreeTrial.objects.create(
#             user=user,
#             start_free_trial_date=today,
#             free_trial_subscription=True,
#             today_sessions_remaining=4,
#             remaining_add_devices=remaining_add_devices
#         )
#         return JsonResponse({
#             "status": "success",
#             "message": "Free trial started successfully.",
#             "user_id": user.id,
#             "package_name": package_name,
#             "start_date": free_trial.start_free_trial_date.strftime("%Y-%m-%d"),
#             "free_trial_subscription": free_trial.free_trial_subscription,
#             "remaining_add_devices": free_trial.remaining_add_devices,
#         })

#     # Handle paid subscriptions as before
#     try:
#         # --- iOS receipt validation ---
#         if platform == "ios":
#             result = validate_ios_receipt(receipt)
#             if result.get("status") != 0:
#                 return JsonResponse({"status": "failed", "error": "Invalid iOS receipt", "details": result})
#             receipt_info = result.get("latest_receipt_info", [])
#             if not receipt_info:
#                 return JsonResponse({"status": "failed", "error": "No subscription info in receipt"})
#             latest_info = receipt_info[-1]
#             product_id = latest_info["product_id"]
#             start_date = timezone.make_aware(
#                 datetime.fromtimestamp(int(latest_info["purchase_date_ms"]) / 1000),
#                 dt_timezone.utc
#             )
#             expiry_date = timezone.make_aware(
#                 datetime.fromtimestamp(int(latest_info["expires_date_ms"]) / 1000),
#                 dt_timezone.utc
#             )

#         # --- Android receipt validation ---
#         elif platform == "android":
#             result = validate_android_receipt(
#                 package_name=android_package,
#                 product_id=product_id,
#                 purchase_token=receipt
#             )
#             if result.get("_type") == "subscription":
#                 if "expiryTimeMillis" not in result:
#                     return JsonResponse(
#                         {"status": "failed", "error": "Invalid Android subscription", "details": result})
#                 product_id = product_id or result.get("subscriptionId")
#                 start_date = timezone.make_aware(
#                     datetime.fromtimestamp(int(result["startTimeMillis"]) / 1000),
#                     dt_timezone.utc
#                 )
#                 expiry_date = timezone.make_aware(
#                     datetime.fromtimestamp(int(result["expiryTimeMillis"]) / 1000),
#                     dt_timezone.utc
#                 )
#             elif result.get("_type") == "product":
#                 if "purchaseTimeMillis" not in result:
#                     return JsonResponse({"status": "failed", "error": "Invalid Android product", "details": result})
#                 product_id = product_id or result.get("productId")
#                 start_date = timezone.make_aware(
#                     datetime.fromtimestamp(int(result["purchaseTimeMillis"]) / 1000),
#                     dt_timezone.utc
#                 )
#                 expiry_date = start_date
#             else:
#                 return JsonResponse({"status": "failed", "error": "Unknown Android validation type"})
#         else:
#             return JsonResponse({"status": "failed", "error": "Invalid platform"})

#         today = timezone.now().date()
#         # Remove old subscriptions for this user
#         BasicMonthly.objects.filter(user=user).delete()
#         BasicYearly.objects.filter(user=user).delete()
#         FamilyMonthly.objects.filter(user=user).delete()
#         FamilyYearly.objects.filter(user=user).delete()

#         # Create new subscription object based on package_name
#         if package_name == "Basic Monthly":
#             BasicMonthly.objects.create(
#                 user=user,
#                 start_date=today,
#                 end_date=today + timedelta(days=30),
#                 remaining_add_devices=remaining_add_devices
#             )
#         elif package_name == "Basic Yearly":
#             BasicYearly.objects.create(
#                 user=user,
#                 start_date=today,
#                 end_date=today + timedelta(days=365),
#                 remaining_add_devices=remaining_add_devices
#             )
#         elif package_name == "Family Monthly":
#             FamilyMonthly.objects.create(
#                 user=user,
#                 start_date=today,
#                 end_date=today + timedelta(days=30),
#                 remaining_add_devices=remaining_add_devices
#             )
#         elif package_name == "Family Yearly":
#             FamilyYearly.objects.create(
#                 user=user,
#                 start_date=today,
#                 end_date=today + timedelta(days=365),
#                 remaining_add_devices=remaining_add_devices
#             )

#         # Remove old subscriptions for this user (Subscription table)
#         Subscription.objects.filter(user=user).delete()

#         # Save or update central Subscription model
#         subscription, created = Subscription.objects.update_or_create(
#             user=user,
#             platform=platform,
#             product_id=product_id,
#             defaults={
#                 "purchase_token": receipt,
#                 "start_date": start_date,
#                 "expiry_date": expiry_date,
#                 "is_active": expiry_date > timezone.now(),
#             }
#         )

#         return JsonResponse({
#             "status": "success",
#             "subscription_id": subscription.id,
#             "is_active": subscription.is_active,
#             "start_date": subscription.start_date.isoformat(),
#             "expiry_date": subscription.expiry_date.isoformat(),
#             "package_name": package_name,
#             "remaining_add_devices": remaining_add_devices,
#         })

#     except HttpError as e:
#         return JsonResponse({"status": "failed", "error": "Google API error", "details": str(e)})
#     except Exception as e:
#         return JsonResponse({"status": "failed", "error": str(e)})

######################################################################################################

# @csrf_exempt
# def get_user_info(request):
#     if request.method != "POST":
#         return JsonResponse({"status": "failed", "error": "Invalid request"})

#     user_id = request.POST.get("user_id")
#     status_flag = request.POST.get("status")  # "true" or "false"

#     if not user_id:
#         return JsonResponse({"status": "failed", "error": "user_id is required"})

#     try:
#         user = CustomUser.objects.get(id=user_id)
#     except CustomUser.DoesNotExist:
#         return JsonResponse({"status": "failed", "error": "User not found"})

#     # --- STEP 1: Handle status flag ---
#     if user.is_child_user:
#         parent_user = CustomUser.objects.filter(phone_number=user.phone_number, is_child_user=False).first()
#         if parent_user:
#             # Check parent's subscription status
#             refresh_data = refresh_subscription_status(parent_user)
#                 # Check if parent has Basic Monthly or Basic Yearly
#             parent_basic_monthly = hasattr(parent_user, "basic_monthly")
#             parent_basic_yearly = hasattr(parent_user, "basic_yearly")
#             if parent_basic_monthly or parent_basic_yearly:
#                 is_active = False
#             elif refresh_data.get("status") == "failed":
#                 is_active = False
#             else:
#                 is_active = refresh_data.get("is_active", False)
#         else:
#             is_active = False
#     else:
#         # Normal flow for non-child user
#         if status_flag == "false":
#             latest_sub = Subscription.objects.filter(user=user).order_by("-created_at").first()
#             if latest_sub:
#                 latest_sub.is_active = False
#                 latest_sub.save(update_fields=["is_active"])
#                 is_active = False
#             else:
#                 is_active = False
#         else:
#             refresh_data = refresh_subscription_status(user)
#             if refresh_data.get("status") == "failed":
#                 is_active = False
#             else:
#                 is_active = refresh_data.get("is_active", False)

#     # --- defaults ---
#     free_trial_subscription = False
#     days_remaining = None
#     today_sessions_remaining = None
#     today_next_session_time = None
#     remaining_add_devices = None
#     package_name = None
#     package_start_date = None
#     package_end_date = None
#     status = None
#     package_price = None

#     # --- 1. Free trial ---
#     if hasattr(user, "free_trial"):
#         free_trial = user.free_trial
#         free_trial_subscription = free_trial.free_trial_subscription
#         days_remaining = free_trial.days_remaining
#         today_sessions_remaining = free_trial.today_sessions_remaining
#         today_next_session_time = (
#             localtime(free_trial.today_next_session_time).strftime("%Y-%m-%d %H:%M:%S")
#             if free_trial.today_next_session_time else None
#         )
#         remaining_add_devices = free_trial.remaining_add_devices
#         package_name = "Free Trial"
#         package_start_date = (
#             free_trial.start_free_trial_date.strftime("%Y-%m-%d")
#             if free_trial.start_free_trial_date else None
#         )
#         package_end_date = None
#         status = free_trial.status
#         package_price = free_trial.package_price  # ✅ from FreeTrial model

#     # --- 2. Paid subscription ---
#     paid_sub = None
#     if hasattr(user, "family_yearly"):
#         paid_sub = user.family_yearly
#         paid_name = "Family Yearly"
#     elif hasattr(user, "family_monthly"):
#         paid_sub = user.family_monthly
#         paid_name = "Family Monthly"
#     elif hasattr(user, "basic_yearly"):
#         paid_sub = user.basic_yearly
#         paid_name = "Basic Yearly"
#     elif hasattr(user, "basic_monthly"):
#         paid_sub = user.basic_monthly
#         paid_name = "Basic Monthly"

#     if paid_sub:
#         remaining_add_devices = paid_sub.remaining_add_devices
#         package_name = paid_name
#         package_start_date = (
#             paid_sub.start_date.strftime("%Y-%m-%d") if paid_sub.start_date else None
#         )
#         package_end_date = (
#             paid_sub.end_date.strftime("%Y-%m-%d") if paid_sub.end_date else None
#         )
#         status = paid_sub.status
        
#         #  Only get from Subscription table if not a free trial
#         latest_sub = Subscription.objects.filter(user=user).order_by("-created_at").first()
#         if latest_sub:
#             package_price = latest_sub.package_price
#         #  Get price from Subscription table (not BasicMonthly/Yearly)
#         # latest_sub = Subscription.objects.filter(user=user).order_by("-created_at").first()
#         # package_price = latest_sub.package_price if latest_sub else None
        

#     return JsonResponse({
#         "status": "success",
#         "email": user.email,
#         "phone_number": user.phone_number,
#         "pin": user.pin,
#         "is_child_user": user.is_child_user,
#         "free_trial_subscription": free_trial_subscription,
#         "days_remaining": days_remaining,
#         "today_sessions_remaining": today_sessions_remaining,
#         "today_next_session_time": today_next_session_time,
#         "remaining_add_devices": remaining_add_devices,
#         "package_name": package_name,
#         "package_price": package_price,
#         "package_start_date": package_start_date,
#         "package_end_date": package_end_date,
#         "subscription_status": status,
#         "is_active": is_active,
#     })

###############################################################################################

# @csrf_exempt 
# def login_view(request):
#     if request.method == "POST":
#         email = request.POST.get("email")
#         password = request.POST.get("password")
#         status_flag = request.POST.get("status")  # "true" or "false"
#         print('email password for login ', email, password)

#         if not email or not password:
#             return JsonResponse({"error": "Email and password are required", "status": "failed"})
        
#         try:
#             user = CustomUser.objects.get(email=email)
#         except CustomUser.DoesNotExist:
#             return JsonResponse({"error": "User not found", "status": "failed"})

#         user = authenticate(username=email, password=password) 
#         if user is None:
#             return JsonResponse({"error": "Invalid password", "status": "failed"})

#         if not user.is_verified:
#             return JsonResponse({"error": "Account not verified. Please verify your email.","status": "failed"})

#         # --- STEP 1: Handle is_active logic ---
#         if user.is_child_user:
#             # Ignore status_flag for child users
#             parent_user = CustomUser.objects.filter(phone_number=user.phone_number, is_child_user=False).first()
#             if parent_user:
#                 refresh_data = refresh_subscription_status(parent_user)
#                 parent_basic_monthly = hasattr(parent_user, "basic_monthly")
#                 parent_basic_yearly = hasattr(parent_user, "basic_yearly")
#                 if parent_basic_monthly or parent_basic_yearly:
#                     is_active = False
#                 elif refresh_data.get("status") == "failed":
#                     is_active = False
#                 else:
#                     is_active = refresh_data.get("is_active", False)
#             else:
#                 is_active = False
#         else:
#             # Apply status_flag only for non-child users
#             if status_flag == "false":
#                 latest_sub = Subscription.objects.filter(user=user).order_by("-created_at").first()
#                 if latest_sub:
#                     latest_sub.is_active = False
#                     latest_sub.save(update_fields=["is_active"])
#                 is_active = False
#             else:
#                 refresh_data = refresh_subscription_status(user)
#                 if refresh_data.get("status") == "failed":
#                     is_active = False
#                 else:
#                     is_active = refresh_data.get("is_active", False)

#         # --- defaults ---
#         free_trial_status = False
#         days_remaining = None
#         today_sessions_remaining = None
#         today_next_session_time = None
#         remaining_add_devices = None
#         package_name = None
#         package_start_date = None
#         package_end_date = None
#         status = None
#         package_price=None

#         # --- 2. Free trial ---
#         if hasattr(user, "free_trial"):
#             free_trial = user.free_trial
#             free_trial_status = free_trial.free_trial_subscription
#             days_remaining = free_trial.days_remaining
#             today_sessions_remaining = free_trial.today_sessions_remaining
#             today_next_session_time = (
#                 localtime(free_trial.today_next_session_time).strftime("%Y-%m-%d %H:%M:%S") 
#                 if free_trial.today_next_session_time else None
#             )
#             remaining_add_devices = free_trial.remaining_add_devices
#             package_name = "Free Trial"
#             package_start_date = (
#                 free_trial.start_free_trial_date.strftime("%Y-%m-%d")
#                 if free_trial.start_free_trial_date else None
#             )
#             package_end_date = None
#             status = free_trial.status
#             package_price = free_trial.package_price  #  from FreeTrial model
#         # --- 3. Paid subscription ---
#         paid_sub = None
#         if hasattr(user, "family_yearly"):
#             paid_sub = user.family_yearly
#             paid_name = "Family Yearly"
#         elif hasattr(user, "family_monthly"):
#             paid_sub = user.family_monthly
#             paid_name = "Family Monthly"
#         elif hasattr(user, "basic_yearly"):
#             paid_sub = user.basic_yearly
#             paid_name = "Basic Yearly"
#         elif hasattr(user, "basic_monthly"):
#             paid_sub = user.basic_monthly
#             paid_name = "Basic Monthly"
#         if paid_sub:
#             remaining_add_devices = paid_sub.remaining_add_devices
#             package_name = paid_name
#             package_start_date = (
#                 paid_sub.start_date.strftime("%Y-%m-%d") if paid_sub.start_date else None
#             )
#             package_end_date = (
#                 paid_sub.end_date.strftime("%Y-%m-%d") if paid_sub.end_date else None
#             )
#             status = paid_sub.status
#             #  Only get from Subscription table if not a free trial
#             latest_sub = Subscription.objects.filter(user=user).order_by("-created_at").first()
#             if latest_sub:
#                 package_price = latest_sub.package_price
#             #  Get price from Subscription table (not BasicMonthly/Yearly)
#             # latest_sub = Subscription.objects.filter(user=user).order_by("-created_at").first()
#             # package_price = latest_sub.package_price if latest_sub else None
#         # --- STEP 2: Always sync latest subscription from DB ---
#         try:
#             latest_sub = Subscription.objects.filter(user=user).latest("created_at")
#             is_active = latest_sub.is_active
#         except Subscription.DoesNotExist:
#             pass  # no subscriptions yet
#         return JsonResponse({
#             "message": "Login successful",
#             "status": "success",
#             "user_id": user.id,
#             "email": user.email,
#             "first_name": user.first_name,
#             "last_name": user.last_name,
#             "full_name": user.full_name,
#             "phone_number": user.phone_number,
#             "pin": user.pin,
#             "is_child_user": user.is_child_user,
#             "free_trial_subscription": free_trial_status,
#             "days_remaining": days_remaining,
#             "today_sessions_remaining": today_sessions_remaining,
#             "today_next_session_time": today_next_session_time,
#             "remaining_add_devices": remaining_add_devices,
#             "package_name": package_name,
#             "package_price": package_price,
#             "package_start_date": package_start_date,
#             "package_end_date": package_end_date,
#             "subscription_status": status,
#             "is_active": is_active,
#         })
#     return JsonResponse({"error": "Only POST method allowed","status": "failed"})

####################################################################################

# @csrf_exempt
# def cancel_subscription(request):
#     if request.method != "POST":
#         return JsonResponse({"status": "failed", "error": "Invalid request method"})
#     user_id = request.POST.get("user_id")
#     where_from = request.POST.get("where_from")  # ✅ new parameter
#     if not user_id or not where_from:
#         return JsonResponse({"status": "failed", "error": "user_id and where_from are required"})
#     try:
#         user = CustomUser.objects.get(id=user_id)
#     except CustomUser.DoesNotExist:
#         return JsonResponse({"status": "failed", "error": "User not found"})
#     # ✅ Case 2: If "start", check FreeTrial first
#     if where_from == "start":
#         try:
#             free_trial = FreeTrial.objects.get(user=user)
#             if free_trial.status == "Active":
#                 return JsonResponse({
#                     "status": "success",
#                     "message": "Free Trial is still active. No cancellation performed."
#                 })
#             # if status == "Cancelled", continue to normal flow
#         except FreeTrial.DoesNotExist:
#             pass  # no free trial, continue to normal flow
#     # ✅ Normal cancellation flow (applies to "between" or "start" if free trial cancelled)
#     subscription_models = [BasicMonthly, BasicYearly, FamilyMonthly, FamilyYearly, FreeTrial]
#     cancelled = False
#     subscription_name = None
#     for model in subscription_models:
#         try:
#             subscription = model.objects.get(user=user)
#             subscription.status = "Cancelled"
#             subscription.save()
#             cancelled = True
#             subscription_name = model.__name__
#             break  # stop after first subscription found
#         except model.DoesNotExist:
#             continue
#     if cancelled:
#         return JsonResponse({
#             "status": "success",
#             "message": f"{subscription_name} subscription cancelled successfully."
#         })
#     else:
#         return JsonResponse({
#             "status": "no_active_subscription",
#             "error": "No active subscription found for this user."
#         })

########################################################################################

# @csrf_exempt
# def validate_subscription(request):
#     if request.method != "POST":
#         return JsonResponse({"status": "failed", "error": "Invalid request"})

#     platform = request.POST.get("platform")
#     receipt = request.POST.get("receipt")
#     user_id = request.POST.get("user_id")
#     product_id = request.POST.get("product_id")  # optional
#     package_name = request.POST.get("package_name")
#     remaining_add_devices = request.POST.get("remaining_add_devices")
#     package_price = request.POST.get("package_price")
#     original_transaction_id = request.POST.get("original_transaction_id")
#     transaction_identifier = request.POST.get("transaction_identifier")
#     android_package = settings.ANDROID_PACKAGE_NAME

#     if not platform or not receipt or not user_id or not package_name:
#         return JsonResponse({"status": "failed", "error": "Missing required fields"})

#     try:
#         user = CustomUser.objects.get(id=user_id)
#     except CustomUser.DoesNotExist:
#         return JsonResponse({"status": "failed", "error": "User not found"})

#     # Handle Free Trial separately
#     if package_name == "Free Trial":
#         today = timezone.now().date()
#         FreeTrial.objects.filter(user=user).delete()
#         free_trial = FreeTrial.objects.create(
#             user=user,
#             start_free_trial_date=today,
#             free_trial_subscription=True,
#             today_sessions_remaining=4,
#             remaining_add_devices=0,
#             package_price="00/10-Days",
#         )
#         return JsonResponse({
#             "status": "success",
#             "message": "Free trial started successfully.",
#             "user_id": user.id,
#             "package_name": package_name,
#             "start_date": free_trial.start_free_trial_date.strftime("%Y-%m-%d"),
#             "free_trial_subscription": free_trial.free_trial_subscription,
#             "remaining_add_devices": free_trial.remaining_add_devices,
#         })
#     if not original_transaction_id:
#         return JsonResponse({"status": "failed", "error": "Missing required fields"})
#     try:
#         # --- iOS receipt validation ---
#         if platform == "ios":
#             # Check if receipt already used by the same user
#             same_user_match = Subscription.objects.filter(user=user, transaction_id=original_transaction_id).exists()
#             if same_user_match:
#                 return JsonResponse({
#                     "status": "failed",
#                     "error": "This transaction_id has already been used by the same user."
#                 })

#             # Check if receipt already used by another user
#             other_user_match = Subscription.objects.filter(transaction_id=original_transaction_id).exclude(user=user).exists()
#             if other_user_match:
#                 return JsonResponse({
#                     "status": "failed",
#                     "error": "This transaction_id has already been used by another user."
#                 })

#             # If not found, continue validation
#             result = validate_ios_receipt(receipt)
#             if result.get("status") != 0:
#                 return JsonResponse({"status": "failed", "error": "Invalid iOS receipt", "details": result})
#             receipt_info = result.get("latest_receipt_info", [])
#             if not receipt_info:
#                 return JsonResponse({"status": "failed", "error": "No subscription info in receipt"})
#             latest_info = receipt_info[-1]
#             product_id = latest_info["product_id"]
#             start_date = timezone.make_aware(
#                 datetime.fromtimestamp(int(latest_info["purchase_date_ms"]) / 1000),
#                 dt_timezone.utc
#             )
#             expiry_date = timezone.make_aware(
#                 datetime.fromtimestamp(int(latest_info["expires_date_ms"]) / 1000),
#                 dt_timezone.utc
#             )
#             # 🔍 Check if any subscription already exists with this transaction_identifier
#             existing_sub = Subscription.objects.filter(transaction_identifier=transaction_identifier).first()

#             if existing_sub:
#                 print("Found existing subscription:", existing_sub)

#                 # ✅ Compare product_id
#                 if existing_sub.product_id == product_id:
#                     return JsonResponse({
#                         "status": "failed",
#                         "error": "This subscription was already linked to login Apple ID."
#                     })
#                 else:
#                     # ⚙️ Different product_id → continue to create/update
#                     match = Subscription.objects.filter(user=user).first()
#                     print("match:", match)

#                     current_transaction_id = None
#                     if match:
#                         current_transaction_id = match.transaction_id
#                         print("current_transaction_id:", current_transaction_id)
#                     else:
#                         print("No existing subscription found for user")

#                     today = timezone.now().date()

#                     # 🧹 Clean up old subscriptions for this user
#                     BasicMonthly.objects.filter(user=user).delete()
#                     BasicYearly.objects.filter(user=user).delete()
#                     FamilyMonthly.objects.filter(user=user).delete()
#                     FamilyYearly.objects.filter(user=user).delete()
#                     Subscription.objects.filter(user=user).delete()

#                     # 💾 Create a new subscription if needed
#                     if not current_transaction_id:
#                         subscription, created = Subscription.objects.update_or_create(
#                             user=user,
#                             platform=platform,
#                             product_id=product_id,
#                             package_price=package_price,
#                             transaction_id=original_transaction_id,
#                             transaction_identifier=original_transaction_id,
#                             defaults={
#                                 "purchase_token": receipt,
#                                 "start_date": start_date,
#                                 "expiry_date": expiry_date,
#                                 "is_active": expiry_date > timezone.now(),
#                             }
#                         )
#             else:
#                 # ⚙️ No existing subscription found → proceed normally
#                 match = Subscription.objects.filter(user=user).first()
#                 print("match:", match)

#                 current_transaction_id = None
#                 if match:
#                     current_transaction_id = match.transaction_id
#                     print("current_transaction_id:", current_transaction_id)
#                 else:
#                     print("No existing subscription found for user")

#                 today = timezone.now().date()

#                 # 🧹 Clean up old subscriptions for this user
#                 BasicMonthly.objects.filter(user=user).delete()
#                 BasicYearly.objects.filter(user=user).delete()
#                 FamilyMonthly.objects.filter(user=user).delete()
#                 FamilyYearly.objects.filter(user=user).delete()
#                 Subscription.objects.filter(user=user).delete()

#                 # 💾 Create new subscription
#                 if not current_transaction_id:
#                     subscription, created = Subscription.objects.update_or_create(
#                         user=user,
#                         platform=platform,
#                         product_id=product_id,
#                         package_price=package_price,
#                         transaction_id=original_transaction_id,
#                         transaction_identifier=original_transaction_id,
#                         defaults={
#                             "purchase_token": receipt,
#                             "start_date": start_date,
#                             "expiry_date": expiry_date,
#                             "is_active": expiry_date > timezone.now(),
#                         }
#                     )
                
#                 else:
#                     # Save or update central Subscription model
#                     subscription, created = Subscription.objects.update_or_create(
#                         user=user,
#                         platform=platform,
#                         product_id=product_id,
#                         package_price=package_price,
#                         transaction_id=original_transaction_id,
#                         transaction_identifier=transaction_identifier,
#                         defaults={
#                             "purchase_token": receipt,
#                             "start_date": start_date,
#                             "expiry_date": expiry_date,
#                             "is_active": expiry_date > timezone.now(),
#                         }
#                     )
#         # --- Android receipt validation ---
#         elif platform == "android":
#             result = validate_android_receipt(
#                 package_name=android_package,
#                 product_id=product_id,
#                 purchase_token=receipt
#             )
#             if result.get("_type") == "subscription":
#                 if "expiryTimeMillis" not in result:
#                     return JsonResponse(
#                         {"status": "failed", "error": "Invalid Android subscription", "details": result})
#                 product_id = product_id or result.get("subscriptionId")
#                 start_date = timezone.make_aware(
#                     datetime.fromtimestamp(int(result["startTimeMillis"]) / 1000),
#                     dt_timezone.utc
#                 )
#                 expiry_date = timezone.make_aware(
#                     datetime.fromtimestamp(int(result["expiryTimeMillis"]) / 1000),
#                     dt_timezone.utc
#                 )
#                 today = timezone.now().date()
#                 BasicMonthly.objects.filter(user=user).delete()
#                 BasicYearly.objects.filter(user=user).delete()
#                 FamilyMonthly.objects.filter(user=user).delete()
#                 FamilyYearly.objects.filter(user=user).delete()
#                 Subscription.objects.filter(user=user).delete()
#                 subscription, created = Subscription.objects.update_or_create(
#                     user=user,
#                     platform=platform,
#                     product_id=product_id,
#                     package_price=package_price,
#                     defaults={
#                         "purchase_token": receipt,
#                         "start_date": start_date,
#                         "expiry_date": expiry_date,
#                         "is_active": expiry_date > timezone.now(),
#                     }
#                 )
#                 free_trial, created = FreeTrial.objects.update_or_create(
#                     user=user,  # lookup field (used to find an existing record)
#                     defaults={
#                         "start_free_trial_date": today,
#                         "free_trial_subscription": "used",
#                         "today_sessions_remaining": 0,
#                         "remaining_add_devices": 0,
#                         "package_price": "00/10-Days",
#                     },
#                 )
        
#             else:
#                 return JsonResponse({"status": "failed", "error": "Unknown Android validation type"})
#         else:
#             return JsonResponse({"status": "failed", "error": "Invalid platform"})


#         # Create new subscription object based on package_name
#         if package_name == "Basic Monthly":
#             BasicMonthly.objects.create(
#                 user=user,
#                 start_date=today,
#                 end_date=today + timedelta(days=30),
#                 remaining_add_devices=remaining_add_devices
#             )
#         elif package_name == "Basic Yearly":
#             BasicYearly.objects.create(
#                 user=user,
#                 start_date=today,
#                 end_date=today + timedelta(days=365),
#                 remaining_add_devices=remaining_add_devices
#             )
#         elif package_name == "Family Monthly":
#             FamilyMonthly.objects.create(
#                 user=user,
#                 start_date=today,
#                 end_date=today + timedelta(days=30),
#                 remaining_add_devices=remaining_add_devices
#             )
#         elif package_name == "Family Yearly":
#             FamilyYearly.objects.create(
#                 user=user,
#                 start_date=today,
#                 end_date=today + timedelta(days=365),
#                 remaining_add_devices=remaining_add_devices
#             )

#         # --- NEW: Assign/cancel child subscriptions ---
#         child_users = CustomUser.objects.filter(phone_number=user.phone_number, is_child_user=True)
#         if package_name in ["Family Monthly", "Family Yearly"]:
#             # Assign family subscription to child users
#             for child in child_users:
#                 BasicMonthly.objects.filter(user=child).delete()
#                 BasicYearly.objects.filter(user=child).delete()
#                 FamilyMonthly.objects.filter(user=child).delete()
#                 FamilyYearly.objects.filter(user=child).delete()
#                 Subscription.objects.filter(user=child).delete()

#                 if package_name == "Family Monthly":
#                     FamilyMonthly.objects.create(
#                         user=child,
#                         start_date=today,
#                         end_date=today + timedelta(days=30),
#                         remaining_add_devices=remaining_add_devices
#                     )
#                 else:  # Family Yearly
#                     FamilyYearly.objects.create(
#                         user=child,
#                         start_date=today,
#                         end_date=today + timedelta(days=365),
#                         remaining_add_devices=remaining_add_devices
#                     )

#                 Subscription.objects.update_or_create(
#                     user=child,
#                     platform=platform,
#                     product_id=product_id,
#                     package_price=package_price,
#                     transaction_id=original_transaction_id,
#                     transaction_identifier=transaction_identifier,
#                     defaults={
#                         "purchase_token": receipt,
#                         "start_date": start_date,
#                         "expiry_date": expiry_date,
#                         "is_active": expiry_date > timezone.now(),
#                     }
#                 )
#         elif package_name in ["Basic Monthly", "Basic Yearly"]:
#             # Cancel all child subscriptions if parent switches to Basic plan
#             for child in child_users:
#                 for model in [BasicMonthly, BasicYearly, FamilyMonthly, FamilyYearly]:
#                     try:
#                         sub = model.objects.get(user=child)
#                         sub.status = "Cancelled"
#                         sub.save(update_fields=["status"])
#                     except model.DoesNotExist:
#                         pass
#                 Subscription.objects.filter(user=child).update(is_active=False)

#         return JsonResponse({
#             "status": "success",
#             "subscription_id": subscription.id,
#             "is_active": subscription.is_active,
#             "start_date": subscription.start_date.isoformat(),
#             "expiry_date": subscription.expiry_date.isoformat(),
#             "package_name": package_name,
#             "remaining_add_devices": remaining_add_devices,
#         })

#     except HttpError as e:
#         return JsonResponse({"status": "failed", "error": "Google API error", "details": str(e)})
#     except Exception as e:
#         return JsonResponse({"status": "failed", "error": str(e)})




# @csrf_exempt
# def get_user_info(request):
#     if request.method != "POST":
#         return JsonResponse({"status": "failed", "error": "Invalid request"})

#     user_id = request.POST.get("user_id")
#     status_flag = request.POST.get("status")  # "true" or "false"
#     raw_tokens = request.POST.getlist("purchase_tokens[]")  # ✅ receive tokens array from frontend
    
#     purchase_tokens = []
#     for token in raw_tokens:
#         purchase_tokens.extend([t.strip() for t in token.split(",") if t.strip()])

#     if not user_id:
#         return JsonResponse({"status": "failed", "error": "user_id is required"})

#     try:
#         user = CustomUser.objects.get(id=user_id)
#     except CustomUser.DoesNotExist:
#         return JsonResponse({"status": "failed", "error": "User not found"})

#     # --- STEP 1: Handle status flag ---
#     if user.is_child_user:
#         parent_user = CustomUser.objects.filter(phone_number=user.phone_number, is_child_user=False).first()
#         if parent_user:
#             refresh_data = refresh_subscription_status(parent_user)
#             parent_basic_monthly = hasattr(parent_user, "basic_monthly")
#             parent_basic_yearly = hasattr(parent_user, "basic_yearly")
#             if parent_basic_monthly or parent_basic_yearly:
#                 is_active = False
#             elif refresh_data.get("status") == "failed":
#                 is_active = False
#             else:
#                 is_active = refresh_data.get("is_active", False)
#         else:
#             is_active = False

#     else:
#         # --- For non-child users ---
#         if status_flag == "false":
#                 # Refresh subscription data and determine active state
#                 refresh_data = refresh_subscription_status(user)
#                 print('refresh_data',refresh_data)
#                 is_active = (
#                     refresh_data.get("is_active", False)
#                     if refresh_data.get("status") != "failed"
#                     else False
#                 )

#         else:
#                 # Check if any purchase token matches user's subscriptions
#                 match_found = Subscription.objects.filter(
#                     user=user, purchase_token__in=purchase_tokens
#                 ).exists() if purchase_tokens else False

#                 if not match_found:
#                     refresh_data = refresh_subscription_status(user)
#                     print("refresh_data", refresh_data)
#                     is_active = refresh_data.get("is_active")
#                 else:
#                     is_active = True  # Match found → keep active

#             # Update latest subscription record in DB
#         latest_sub = Subscription.objects.filter(user=user).order_by("-created_at").first()
#         if latest_sub:
#             latest_sub.is_active = is_active
#             latest_sub.save(update_fields=["is_active"])


#     # --- defaults ---
#     free_trial_subscription = False
#     days_remaining = None
#     today_sessions_remaining = None
#     today_next_session_time = None
#     remaining_add_devices = None
#     package_name = None
#     package_start_date = None
#     package_end_date = None
#     status = None
#     package_price = None

#     # --- 1. Free trial ---
#     if hasattr(user, "free_trial"):
#         free_trial = user.free_trial
#         free_trial_subscription = free_trial.free_trial_subscription
#         days_remaining = free_trial.days_remaining
#         today_sessions_remaining = free_trial.today_sessions_remaining
#         today_next_session_time = (
#             localtime(free_trial.today_next_session_time).strftime("%Y-%m-%d %H:%M:%S")
#             if free_trial.today_next_session_time else None
#         )
#         remaining_add_devices = free_trial.remaining_add_devices
#         package_name = "Free Trial"
#         package_start_date = (
#             free_trial.start_free_trial_date.strftime("%Y-%m-%d")
#             if free_trial.start_free_trial_date else None
#         )
#         package_end_date = None
#         status = free_trial.status
#         package_price = free_trial.package_price

#     # --- 2. Paid subscription ---
#     paid_sub = None
#     if hasattr(user, "family_yearly"):
#         paid_sub = user.family_yearly
#         paid_name = "Family Yearly"
#     elif hasattr(user, "family_monthly"):
#         paid_sub = user.family_monthly
#         paid_name = "Family Monthly"
#     elif hasattr(user, "basic_yearly"):
#         paid_sub = user.basic_yearly
#         paid_name = "Basic Yearly"
#     elif hasattr(user, "basic_monthly"):
#         paid_sub = user.basic_monthly
#         paid_name = "Basic Monthly"

#     if paid_sub:
#         remaining_add_devices = paid_sub.remaining_add_devices
#         package_name = paid_name
#         package_start_date = (
#             paid_sub.start_date.strftime("%Y-%m-%d") if paid_sub.start_date else None
#         )
#         package_end_date = (
#             paid_sub.end_date.strftime("%Y-%m-%d") if paid_sub.end_date else None
#         )
#         status = paid_sub.status

#         latest_sub = Subscription.objects.filter(user=user).order_by("-created_at").first()
#         if latest_sub:
#             package_price = latest_sub.package_price

#     # --- STEP 2: Sync latest subscription ---
#     try:
#         latest_sub = Subscription.objects.filter(user=user).latest("created_at")
#         is_active = latest_sub.is_active
#     except Subscription.DoesNotExist:
#         pass

#     return JsonResponse({
#         "status": "success",
#         "email": user.email,
#         "phone_number": user.phone_number,
#         "pin": user.pin,
#         "is_child_user": user.is_child_user,
#         "free_trial_subscription": free_trial_subscription,
#         "days_remaining": days_remaining,
#         "today_sessions_remaining": today_sessions_remaining,
#         "today_next_session_time": today_next_session_time,
#         "remaining_add_devices": remaining_add_devices,
#         "package_name": package_name,
#         "package_price": package_price,
#         "package_start_date": package_start_date,
#         "package_end_date": package_end_date,
#         "subscription_status": status,
#         "is_active": is_active,
#     })


# ...existing code...
# @csrf_exempt
# def login_view(request):
#     if request.method == "POST":
#         email = request.POST.get("email")
#         password = request.POST.get("password")
#         status_flag = request.POST.get("status")  # "true" or "false"
#         purchase_tokens = request.POST.getlist("purchase_tokens[]")  # <-- ✅ receive array safely
#         print("email password for login ", email, password)
#         print("purchase_tokens from frontend:", purchase_tokens)

#         if not email or not password:
#             return JsonResponse({"error": "Email and password are required", "status": "failed"})

#         try:
#             user = CustomUser.objects.get(email=email)

#         except CustomUser.DoesNotExist:
#             return JsonResponse({"error": "User not found", "status": "failed"})

#         user = authenticate(username=email, password=password)
#         if user is None:
#             return JsonResponse({"error": "Invalid password", "status": "failed"})

#         if not user.is_verified:
#             return JsonResponse({"error": "Account not verified. Please verify your email.", "status": "failed"})
        
#         # ✅ Save last login time
#         user.last_login = timezone.now()
#         user.save(update_fields=["last_login"])

#         # --- STEP 1: Handle is_active logic ---
#         if user.is_child_user:
#             parent_user = CustomUser.objects.filter(phone_number=user.phone_number, is_child_user=False).first()
#             if parent_user:
#                 refresh_data = refresh_subscription_status(parent_user)
#                 parent_basic_monthly = hasattr(parent_user, "basic_monthly")
#                 parent_basic_yearly = hasattr(parent_user, "basic_yearly")
#                 if parent_basic_monthly or parent_basic_yearly:
#                     is_active = False
#                 elif refresh_data.get("status") == "failed":
#                     is_active = False
#                 else:
#                     is_active = refresh_data.get("is_active", False)
#             else:
#                 is_active = False
#         else:
#             if status_flag == "false":
#                 # Refresh subscription data and determine active state
#                 refresh_data = refresh_subscription_status(user)
#                 print('refresh_data',refresh_data)
#                 is_active = (
#                     refresh_data.get("is_active", False)
#                     if refresh_data.get("status") != "failed"
#                     else False
#                 )

#             else:
#                 # Check if any purchase token matches user's subscriptions
#                 match_found = Subscription.objects.filter(
#                     user=user, purchase_token__in=purchase_tokens
#                 ).exists() if purchase_tokens else False

#                 if not match_found:
#                     refresh_data = refresh_subscription_status(user)
#                     print("refresh_data", refresh_data)
#                     is_active = refresh_data.get("is_active")
#                 else:
#                     is_active = True  # Match found → keep active

#             # Update latest subscription record in DB
#             latest_sub = Subscription.objects.filter(user=user).order_by("-created_at").first()
#             if latest_sub:
#                 latest_sub.is_active = is_active
#                 latest_sub.save(update_fields=["is_active"])


#         # --- defaults ---
#         free_trial_status = False
#         days_remaining = None
#         today_sessions_remaining = None
#         today_next_session_time = None
#         remaining_add_devices = None
#         package_name = None
#         package_start_date = None
#         package_end_date = None
#         status = None
#         package_price = None

#         # --- Free Trial ---
#         if hasattr(user, "free_trial"):
#             free_trial = user.free_trial
#             free_trial_status = free_trial.free_trial_subscription
#             days_remaining = free_trial.days_remaining
#             today_sessions_remaining = free_trial.today_sessions_remaining
#             today_next_session_time = (
#                 localtime(free_trial.today_next_session_time).strftime("%Y-%m-%d %H:%M:%S")
#                 if free_trial.today_next_session_time else None
#             )
#             remaining_add_devices = free_trial.remaining_add_devices
#             package_name = "Free Trial"
#             package_start_date = (
#                 free_trial.start_free_trial_date.strftime("%Y-%m-%d")
#                 if free_trial.start_free_trial_date else None
#             )
#             status = free_trial.status
#             package_price = free_trial.package_price

#         # --- Paid subscription ---
#         paid_sub = None
#         if hasattr(user, "family_yearly"):
#             paid_sub = user.family_yearly
#             paid_name = "Family Yearly"
#         elif hasattr(user, "family_monthly"):
#             paid_sub = user.family_monthly
#             paid_name = "Family Monthly"
#         elif hasattr(user, "basic_yearly"):
#             paid_sub = user.basic_yearly
#             paid_name = "Basic Yearly"
#         elif hasattr(user, "basic_monthly"):
#             paid_sub = user.basic_monthly
#             paid_name = "Basic Monthly"

#         if paid_sub:
#             remaining_add_devices = paid_sub.remaining_add_devices
#             package_name = paid_name
#             package_start_date = (
#                 paid_sub.start_date.strftime("%Y-%m-%d") if paid_sub.start_date else None
#             )
#             package_end_date = (
#                 paid_sub.end_date.strftime("%Y-%m-%d") if paid_sub.end_date else None
#             )
#             status = paid_sub.status

#             latest_sub = Subscription.objects.filter(user=user).order_by("-created_at").first()
#             if latest_sub:
#                 package_price = latest_sub.package_price

#         # --- Always sync latest subscription ---
#         try:
#             latest_sub = Subscription.objects.filter(user=user).latest("created_at")
#             is_active = latest_sub.is_active
#         except Subscription.DoesNotExist:
#             pass

#         return JsonResponse({
#             "message": "Login successful",
#             "status": "success",
#             "user_id": user.id,
#             "email": user.email,
#             "first_name": user.first_name,
#             "last_name": user.last_name,
#             "full_name": user.full_name,
#             "phone_number": user.phone_number,
#             "pin": user.pin,
#             "is_child_user": user.is_child_user,
#             "free_trial_subscription": free_trial_status,
#             "days_remaining": days_remaining,
#             "today_sessions_remaining": today_sessions_remaining,
#             "today_next_session_time": today_next_session_time,
#             "remaining_add_devices": remaining_add_devices,
#             "package_name": package_name,
#             "package_price": package_price,
#             "package_start_date": package_start_date,
#             "package_end_date": package_end_date,
#             "subscription_status": status,
#             "is_active": is_active,
#         })

#     return JsonResponse({"error": "Only POST method allowed", "status": "failed"})