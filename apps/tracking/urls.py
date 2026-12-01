from django.urls import path
from . import views

app_name = "tracking"
urlpatterns = [
    path("dashboard/bank/dispatch/", views.bank_dispatches, name="bank"),
    path("dashboard/bank/matches/<int:match_id>/dispatch/", views.create_dispatch, name="create"),
    path("dashboard/hospital/dispatch/", views.hospital_dispatches, name="hospital"),
    path("dashboard/hospital/dispatch/<int:dispatch_id>/receipt/", views.receive_dispatch, name="receive"),
    path("dashboard/journey/<int:unit_id>/", views.journey, name="journey"),
    path("dashboard/bank/journey/<int:unit_id>/event/", views.add_journey_event, name="event"),
]
