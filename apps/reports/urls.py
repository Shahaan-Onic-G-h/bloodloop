from django.urls import path
from . import views

app_name = "reports"
urlpatterns = [path("dashboard/reports/", views.reports_home, name="home"), path("dashboard/reports/<str:report>/<str:fmt>/", views.export_report, name="export"), path("dashboard/admin/settings/", views.admin_settings, name="settings")]
