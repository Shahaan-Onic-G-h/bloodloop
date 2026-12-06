from django.urls import path

from . import views

app_name = "smart_matching"
urlpatterns = [
    path("dashboard/hospital/emergency-requests/<int:request_id>/matches/", views.emergency_matches, name="emergency"),
    path("dashboard/hospital/emergency-requests/<int:request_id>/donors/<int:donor_profile_id>/contact/", views.request_contact, name="contact"),
    path("dashboard/donor/emergency-offers/", views.donor_offers, name="offers"),
    path("dashboard/donor/emergency-offers/<int:offer_id>/respond/", views.respond, name="respond"),
]
