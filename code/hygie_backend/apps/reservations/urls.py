from django.urls import path

from apps.reservations.views.abonnements import (
    AbonnementDetailView,
    AbonnementListCreateView,
    AbonnementMoisView,
)
from apps.reservations.views.reservations import (
    ReservationAnnulerView,
    ReservationConfirmerView,
    ReservationDetailView,
    ReservationListCreateView,
    ReservationTerminerView,
)
from apps.reservations.views.tarification import (
    FormuleAbonnementDetailView,
    FormuleAbonnementListCreateView,
    TypeVehiculeDetailView,
    TypeVehiculeListCreateView,
)
from apps.reservations.views.vehicules import VehiculeDetailView, VehiculeListCreateView

app_name = 'reservations'

urlpatterns = [
    path('types-vehicule/', TypeVehiculeListCreateView.as_view(), name='type-vehicule-list-create'),
    path('types-vehicule/<int:pk>/', TypeVehiculeDetailView.as_view(), name='type-vehicule-detail'),
    path(
        'formules-abonnement/', FormuleAbonnementListCreateView.as_view(),
        name='formule-abonnement-list-create',
    ),
    path(
        'formules-abonnement/<int:pk>/', FormuleAbonnementDetailView.as_view(),
        name='formule-abonnement-detail',
    ),
    path('vehicules/', VehiculeListCreateView.as_view(), name='vehicule-list-create'),
    path('vehicules/<int:pk>/', VehiculeDetailView.as_view(), name='vehicule-detail'),
    path('abonnements/', AbonnementListCreateView.as_view(), name='abonnement-list-create'),
    path('abonnements/<int:pk>/', AbonnementDetailView.as_view(), name='abonnement-detail'),
    path('abonnements/<int:pk>/mois/', AbonnementMoisView.as_view(), name='abonnement-mois'),
    path('reservations/', ReservationListCreateView.as_view(), name='reservation-list-create'),
    path('reservations/<int:pk>/', ReservationDetailView.as_view(), name='reservation-detail'),
    path('reservations/<int:pk>/annuler/', ReservationAnnulerView.as_view(), name='reservation-annuler'),
    path('reservations/<int:pk>/confirmer/', ReservationConfirmerView.as_view(), name='reservation-confirmer'),
    path('reservations/<int:pk>/terminer/', ReservationTerminerView.as_view(), name='reservation-terminer'),
]