from django.db import models


class BloodGroup(models.TextChoices):
    A_POS = "A+", "A+"
    A_NEG = "A-", "A-"
    B_POS = "B+", "B+"
    B_NEG = "B-", "B-"
    AB_POS = "AB+", "AB+"
    AB_NEG = "AB-", "AB-"
    O_POS = "O+", "O+"
    O_NEG = "O-", "O-"


class Component(models.TextChoices):
    WHOLE = "whole_blood", "Whole blood"
    RBC = "rbc", "Red cells"
    PLATELETS = "platelets", "Platelets"
    PLASMA = "plasma", "Plasma"


class Status(models.TextChoices):
    COLLECTED = "collected", "Collected"
    TESTING = "testing", "In testing"
    AVAILABLE = "available", "Available"
    RESERVED = "reserved", "Reserved"
    QUARANTINED = "quarantined", "Quarantined"
    DISPATCHED = "dispatched", "Dispatched"
    RECEIVED = "received", "Received"
    DAMAGED = "damaged", "Damaged"
    REJECTED = "rejected", "Rejected"
    DISCARDED = "discarded", "Discarded"
