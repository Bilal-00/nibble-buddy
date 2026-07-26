"""
URL configuration for meal_monitoring project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from mealapp import privacy_policy


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('mealapp.urls')),
    path("privacy_policy/", privacy_policy.privacy_policy_request, name="privacy_policy_request"),
    path("account_deletion/", privacy_policy.account_deletion_request, name="account_deletion_request"),
    path("support/", privacy_policy.support_request, name="support_request"),
]
