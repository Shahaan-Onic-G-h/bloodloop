from django.urls import path
from . import views

app_name = "blood_exchange"
urlpatterns = [
    path("dashboard/bank/exchange/", views.exchange_home, name="home"),
    path("dashboard/bank/exchange/offer/", views.offer, name="offer"),
    path("dashboard/bank/exchange/<int:offer_id>/request/", views.ask, name="ask"),
    path("dashboard/bank/exchange/requests/<int:exchange_id>/decision/", views.decide, name="decide"),
    path("dashboard/admin/exchanges/", views.admin_exchanges, name="admin"),
]
