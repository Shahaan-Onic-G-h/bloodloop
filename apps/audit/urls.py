from django.urls import path
from .views import audit_view

app_name = "audit"
urlpatterns = [path("dashboard/admin/audit/", audit_view, name="list")]
