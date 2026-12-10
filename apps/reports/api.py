from rest_framework import generics, serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.core.exceptions import ValidationError as DjangoValidationError
from apps.blood_requests.models import BloodRequest
from apps.blood_requests.services import create_blood_request
from apps.bloodbanks.models import BloodBank
from apps.hospitals.models import Hospital
from apps.inventory.choices import BloodGroup, Component, Status
from apps.inventory.models import BloodUnit
from apps.notifications.models import Notification
from apps.notifications.services import mark_read


class BloodUnitSerializer(serializers.ModelSerializer):
    class Meta:
        model = BloodUnit
        fields = ("id", "unit_code", "blood_group", "component", "volume_ml", "expiry_date", "status", "bank")


class BloodRequestSerializer(serializers.ModelSerializer):
    blood_group = serializers.ChoiceField(choices=BloodGroup.choices)
    component = serializers.ChoiceField(choices=Component.choices)

    class Meta:
        model = BloodRequest
        fields = ("id", "hospital", "patient_reference", "blood_group", "component", "units_requested", "needed_by", "urgency", "status", "notes", "created_at")
        read_only_fields = ("id", "hospital", "status", "created_at")

    def create(self, validated_data):
        user = self.context["request"].user
        try:
            return create_blood_request(user.hospital, user, **validated_data)
        except (DjangoValidationError, Hospital.DoesNotExist) as exc:
            raise serializers.ValidationError(getattr(exc, "messages", [str(exc)]))


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ("id", "title", "message", "url", "is_read", "created_at")


class ScopedAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]


class StockAPI(ScopedAPIView):
    serializer_class = BloodUnitSerializer

    def get_queryset(self):
        user = self.request.user
        demo = user.is_demo
        qs = BloodUnit.objects.filter(is_demo=demo, bank__is_demo=demo, bank__user__is_demo=demo).select_related("bank").order_by("pk")
        if user.role == "blood_bank": return qs.filter(bank__user=user)
        if user.role == "hospital": return qs.filter(request_match__request__hospital__user=user)
        if user.role == "donor": return qs.filter(donor=user)
        return qs


class RequestsAPI(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = BloodRequestSerializer

    def get_queryset(self):
        user = self.request.user
        demo = user.is_demo
        qs = BloodRequest.objects.filter(is_demo=demo, hospital__is_demo=demo, hospital__user__is_demo=demo).select_related("hospital").order_by("pk")
        if user.role == "hospital": return qs.filter(hospital__user=user)
        if user.role == "blood_bank": return qs.filter(matches__bank__user=user).distinct()
        if user.role == "donor": return qs.none()
        return qs

    def create(self, request, *args, **kwargs):
        if request.user.role != "hospital":
            return Response({"detail": "Only hospital accounts can create blood requests."}, status=403)
        return super().create(request, *args, **kwargs)


class UnitsAPI(StockAPI):
    pass


class NotificationsAPI(ScopedAPIView):
    serializer_class = NotificationSerializer

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user).order_by("-created_at", "-pk")


class NotificationReadAPI(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        changed = mark_read(request.user, [pk])
        if not changed: return Response({"detail": "Notification not found."}, status=404)
        return Response({"is_read": True})
