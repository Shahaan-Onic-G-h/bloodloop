from django.urls import path
from . import views

app_name = "donations"
urlpatterns = [
    path("dashboard/donor/appointments/", views.appointments, name="appointments"),
    path("dashboard/bank/appointments/", views.bank_appointments, name="bank_appointments"),
    path("dashboard/bank/appointments/<int:appointment_id>/decision/", views.appointment_decision, name="decision"),
    path("dashboard/bank/appointments/<int:appointment_id>/complete/", views.appointment_complete, name="complete"),
    path("dashboard/donor/eligibility/", views.eligibility_check, name="eligibility"),
    path("dashboard/donor/donations/<int:unit_id>/certificate/", views.certificate, name="certificate"),
]
