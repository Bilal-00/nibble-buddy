from django.urls import path

from mealapp import views, privacy_policy

# from . import views, webhooks

urlpatterns = [ 
               
    path('signup/', views.signup, name='signup'),
    path("logout/", views.logout_view, name="logout"),
    path("forgot-password/", views.forgot_password, name="forgot_password"),
    path("verify/reset-password-otp/", views.reset_password, name="reset_password_otp"),
    path("change-password/", views.change_password, name="change_password"),
    path("send-otp/", views.send_verification_otp, name="send_otp"),
    path("verify-otp/", views.verify_otp, name="verify_otp"),
    path("login/", views.login_view, name="login"),
    path("update-pin/", views.update_pin, name="update-pin"),
    path("verify-pin/", views.verify_pin, name="verify_pin"),
    # path("start-free-trial/", views.start_free_trial, name="start_free_trial"),
    path("contact-us/", views.contact_us_api, name="contact_us_api"),
    path("create-session-report/", views.create_session_report, name="create_session_report"),
    path("list-session-reports/", views.list_session_reports, name="list_session_reports"),
    path("edit-profile/", views.edit_profile, name="edit_profile"),
    path("add-new-device/", views.add_new_device, name="add_new_device"),
    path("update-monitoring-setting/", views.update_monitoring_setting, name="update_monitoring_setting"),
    # path("start-free-trial/", views.start_free_trial, name="start_free_trial"),
    path("start-subscription/", views.start_subscription, name="start_subscription"),
    path("start-session/", views.start_session, name="start_session"),
    path("get-user-info/", views.get_user_info, name="get-user-info"),
    path("get-monitoring-setting/", views.get_monitoring_setting, name="get-monitoring-setting"),
    path("cancel-subscription/", views.cancel_subscription, name="cancel_subscription"),
    path("validate-subscription/", views.validate_subscription, name="validate_subscription"),
    path("check-subscription/", views.check_subscription_status, name="check_subscription_status"),
    path("check-subscriptions/", views.check_subscription, name="check_subscription"),
    path("delete-child-user/", views.delete_child_user_api, name="delete_child_user_api"),
    path("get-child-users/", views.get_child_users_api, name="get_child_users_api"),
    path("delete-user-account/", views.delete_user_account, name="delete_user_account"),
    
    
    path("delete-all-users/", views.delete_all_users, name="delete_all_users"),


]



