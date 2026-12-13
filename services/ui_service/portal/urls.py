from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("medecins/<int:doctor_id>/", views.doctor_detail, name="doctor_detail"),
    path("medecins/<int:doctor_id>/reserver/", views.book, name="book"),
    path("connexion/", views.login_view, name="login"),
    path("inscription/", views.register_view, name="register"),
    path("deconnexion/", views.logout_view, name="logout"),
    path("mes-rendez-vous/", views.my_appointments, name="my_appointments"),
    path("rendez-vous/<int:appointment_id>/annuler/", views.cancel_appointment, name="cancel_appointment"),
    path("agenda/", views.agenda, name="agenda"),
    path("disponibilites/", views.availability, name="availability"),
    path("profil/", views.doctor_profile, name="doctor_profile"),
    path("notifications/", views.notifications, name="notifications"),
    path("admin-portal/medecins/", views.admin_doctors, name="admin_doctors"),
    path("admin-portal/medecins/profil/<int:account_id>/", views.admin_doctor_profile, name="admin_doctor_profile"),
    path("admin-portal/medecins/<int:doctor_id>/statut/", views.admin_doctor_status, name="admin_doctor_status"),
    path("admin-portal/rendez-vous/", views.admin_appointments, name="admin_appointments"),
    path("systeme/", views.system_status, name="system"),
]
