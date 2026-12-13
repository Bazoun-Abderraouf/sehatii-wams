from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("specialties", views.SpecialtyViewSet, basename="specialty")
router.register("wilayas", views.WilayaViewSet, basename="wilaya")
router.register("doctors", views.DoctorViewSet, basename="doctor")
router.register("availability", views.AvailabilityViewSet, basename="availability")

urlpatterns = router.urls
