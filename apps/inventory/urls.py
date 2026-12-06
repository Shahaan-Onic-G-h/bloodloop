from django.urls import path

from . import views

app_name = "inventory"
urlpatterns = [
    path("find-blood/", views.find_blood, name="find"),
    path("dashboard/bank/inventory/", views.inventory_list, name="list"),
    path("dashboard/bank/donations/new/", views.add_unit, name="add"),
    path("dashboard/bank/units/<int:pk>/edit/", views.edit_unit, name="edit"),
    path("dashboard/bank/units/<int:pk>/move/", views.unit_transition, name="move"),
    path("dashboard/bank/testing/", views.testing_list, name="testing"),
    path("dashboard/bank/units/<int:pk>/test/", views.add_test, name="test"),
    path("dashboard/bank/profile/", views.bank_profile, name="profile"),
]
