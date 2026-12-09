from django.urls import path
from drf_spectacular.views import SpectacularAPIView

from . import api, insights

urlpatterns = [
    path("api/health", api.health), path("api/csrf", api.csrf), path("api/login", api.sign_in),
    path("api/session", api.session), path("api/logout", api.sign_out),
    path("api/appointments", api.appointments), path("api/appointments/<str:identifier>", api.appointment),
    path("api/directory", api.directory), path("api/telemetry", api.telemetry),
    path("api/routes", api.routes), path("api/notifications", api.notifications),
    path("api/overview", api.overview), path("api/export", api.export), path("api/schema", SpectacularAPIView.as_view()),
    path("api/analytics", insights.summary), path("api/analytics/predict/<str:kind>", insights.prediction),
]
