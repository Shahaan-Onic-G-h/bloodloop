from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views
from . import public_views
from . import admin_views

app_name = "accounts"
urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("about/", public_views.about, name="about"),
    path("become-a-donor/", public_views.become_donor, name="become_donor"),
    path("find-blood-banks/", public_views.bank_directory, name="banks"),
    path("contact/", public_views.contact, name="contact"),
    path("login/", views.BloodloopLogin.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("register/", views.RegisterView.as_view(), name="register"),
    path("dashboard/", views.dashboard_redirect, name="dashboard"),
    path("dashboard/donor/", views.donor_dashboard, name="donor"),
    path("dashboard/hospital/", views.hospital_dashboard, name="hospital"),
    path("dashboard/bank/", views.blood_bank_dashboard, name="blood_bank"),
    path("dashboard/admin/", views.admin_dashboard, name="admin"),
    path("dashboard/admin/verify/", views.verification_list, name="verify"),
    path("dashboard/admin/verify/<int:pk>/", views.verification_action, name="verify_action"),
    path("dashboard/admin/users/", admin_views.manage_users, name="manage_users"),
    path("dashboard/admin/users/<int:user_id>/status/", admin_views.user_status, name="user_status"),
    path("dashboard/admin/inventory/", admin_views.inventory_monitor, name="inventory_monitor"),
]
