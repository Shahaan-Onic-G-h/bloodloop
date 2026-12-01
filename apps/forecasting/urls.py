from django.urls import path
from . import views

app_name = "forecasting"
urlpatterns = [path("dashboard/analytics/", views.analytics, name="analytics"), path("dashboard/admin/forecast/", views.forecast_dashboard, name="admin")]
