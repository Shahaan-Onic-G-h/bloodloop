from django.urls import path
from . import views

app_name = "blood_requests"
urlpatterns = [
    path("dashboard/hospital/requests/new/", views.create_request, name="create"),
    path("dashboard/hospital/requests/", views.request_history, name="history"),
    path("dashboard/hospital/requests/<int:request_id>/edit/", views.edit_request, name="edit"),
    path("dashboard/hospital/requests/<int:request_id>/cancel/", views.cancel_request, name="cancel"),
    path("dashboard/bank/requests/", views.bank_requests, name="bank"),
    path("dashboard/bank/requests/<int:request_id>/reserve/<int:unit_id>/", views.reserve, name="reserve"),
    path("dashboard/bank/matches/<int:match_id>/approve/", views.approve, name="approve"),
    path("dashboard/bank/matches/<int:match_id>/decline/", views.decline, name="decline"),
]
