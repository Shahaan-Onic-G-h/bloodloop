from django.urls import path

from . import views

app_name = "intelligence"
urlpatterns = [
    path("dashboard/bank/expiry-risk/", views.expiry_dashboard, name="expiry"),
    path("dashboard/network/redistribution/", views.redistribution_dashboard, name="redistribution"),
    path("dashboard/admin/camp-recommender/", views.camp_recommender, name="camps"),
]
