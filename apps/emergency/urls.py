from django.urls import path
from . import views

app_name = "emergency"
urlpatterns = [
    path("dashboard/hospital/radar/", views.radar, name="radar"),
    path("dashboard/hospital/radar/<int:bank_id>/ask/", views.ask_bank, name="ask"),
    path("dashboard/admin/disaster/", views.disaster_dashboard, name="disaster"),
    path("dashboard/admin/disaster/create/", views.create_event_view, name="create"),
    path("dashboard/admin/disaster/<int:event_id>/broadcast/", views.broadcast, name="broadcast"),
    path("dashboard/admin/regional-map/", views.regional_map, name="regional"),
]
