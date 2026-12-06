from django.urls import path

from .views import profile

app_name = "hospitals"
urlpatterns = [path("dashboard/hospital/profile/", profile, name="profile")]
