from django.urls import path
from . import views

app_name = "notifications"
urlpatterns = [path("dashboard/notifications/", views.inbox, name="inbox"), path("dashboard/notifications/read-all/", views.read_all, name="read_all")]
