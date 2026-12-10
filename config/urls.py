from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from apps.reports.api import (
    NotificationReadAPI,
    NotificationsAPI,
    RequestsAPI,
    StockAPI,
    UnitsAPI,
)

urlpatterns = [
    path("api/stock/", StockAPI.as_view(), name="api-stock"),
    path("api/requests/", RequestsAPI.as_view(), name="api-requests"),
    path("api/units/", UnitsAPI.as_view(), name="api-units"),
    path("api/notifications/", NotificationsAPI.as_view(), name="api-notifications"),
    path(
        "api/notifications/<int:pk>/read/",
        NotificationReadAPI.as_view(),
        name="api-notification-read",
    ),
    path("admin/", admin.site.urls),
    path("", include("apps.intelligence.urls")),
    path("", include("apps.cold_chain.urls")),
    path("", include("apps.smart_matching.urls")),
    path("", include("apps.hospitals.urls")),
    path("", include("apps.accounts.urls")),
    path("", include("apps.inventory.urls")),
    path("", include("apps.donors.urls")),
    path("", include("apps.blood_requests.urls")),
    path("", include("apps.tracking.urls")),
    path("", include("apps.blood_exchange.urls")),
    path("", include("apps.notifications.urls")),
    path("", include("apps.audit.urls")),
    path("", include("apps.emergency.urls")),
    path("", include("apps.donations.urls")),
    path("", include("apps.forecasting.urls")),
    path("", include("apps.reports.urls")),
    path("", include("apps.expiry_rescue.urls")),
]

handler403 = "apps.accounts.views.forbidden"

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
