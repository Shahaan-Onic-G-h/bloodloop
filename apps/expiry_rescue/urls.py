from django.urls import path
from .views import rescue_dashboard

app_name = "expiry_rescue"
urlpatterns = [path("dashboard/bank/expiry-rescue/", rescue_dashboard, name="home")]
