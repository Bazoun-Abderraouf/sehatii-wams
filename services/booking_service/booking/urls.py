from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("appointments", views.AppointmentViewSet, basename="appointment")

urlpatterns = [
    path("doctors/<int:doctor_id>/slots/", views.DoctorSlotsView.as_view(), name="doctor-slots"),
] + router.urls
