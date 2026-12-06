from django.urls import path

from . import views

app_name = "cold_chain"
urlpatterns = [
    path("dashboard/bank/cold-chain/", views.dashboard, name="dashboard"),
    path("dashboard/bank/cold-chain/limits/", views.configure_limit, name="limits"),
    path("dashboard/bank/cold-chain/simulate/", views.simulated_reading, name="simulate"),
    path("dashboard/bank/cold-chain/alerts/<int:alert_id>/quarantine/", views.quarantine, name="quarantine"),
    path("dashboard/bank/cold-chain/quarantines/<int:event_id>/review/", views.resolve_quarantine, name="resolve"),
    path("dashboard/bank/cold-chain/alerts/<int:alert_id>/review/", views.review_alert, name="review_alert"),
]
