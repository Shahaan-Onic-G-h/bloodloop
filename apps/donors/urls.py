from django.urls import path

from . import views

app_name = "donors"
urlpatterns = [
    path("dashboard/donor/profile/", views.profile, name="profile"),
    path("dashboard/donor/passport/", views.passport, name="passport"),
    path("dashboard/donor/history/", views.donation_history, name="history"),
    path("dashboard/donor/rare-registry/", views.rare_registry, name="rare"),
    path("dashboard/staff/rare-donors/", views.rare_search, name="rare_search"),
    path("dashboard/admin/rare-donors/<int:registry_id>/verify/", views.verify_rare, name="verify_rare"),
]
