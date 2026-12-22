from django.urls import path

from apps.comptes.views.gestion_utilisateurs import (
    AdministrateurDesactivationView, AdministrateurDetailView, AdministrateurListCreateView,
    AdministrateurReinitialisationView,
    AgentDesactivationView, AgentDetailView, AgentListCreateView, AgentReinitialisationView,
    ClientDesactivationView, ClientDetailView, ClientListView, ClientReinitialisationView,
)
from apps.comptes.views.inscription import ClientInscriptionView
from apps.comptes.views.mot_de_passe import (
    ChangementMotDePasseView, ConfirmationReinitialisationView, DemandeCodeReinitialisationView,
)
from apps.comptes.views.profil import ProfilCourantView
from apps.comptes.views.zones import ZoneDetailView, ZoneListCreateView

app_name = 'comptes'

urlpatterns = [
    path('zones/', ZoneListCreateView.as_view(), name='zone-list-create'),
    path('zones/<int:pk>/', ZoneDetailView.as_view(), name='zone-detail'),

    path('me/', ProfilCourantView.as_view(), name='profil-courant'),
    path('mot-de-passe/', ChangementMotDePasseView.as_view(), name='mot-de-passe'),

    path('mot-de-passe-oublie/', DemandeCodeReinitialisationView.as_view(), name='mot-de-passe-oublie'),
    path('mot-de-passe-oublie/confirmer/', ConfirmationReinitialisationView.as_view(),
         name='mot-de-passe-oublie-confirmer'),

    path('inscription/', ClientInscriptionView.as_view(), name='client-inscription'),

    path('gestion-utilisateurs/agents/', AgentListCreateView.as_view(), name='agent-list-create'),
    path('gestion-utilisateurs/agents/<int:pk>/', AgentDetailView.as_view(), name='agent-detail'),
    path('gestion-utilisateurs/agents/<int:pk>/desactiver/', AgentDesactivationView.as_view(), name='agent-desactiver'),
    path('gestion-utilisateurs/agents/<int:pk>/reinitialiser-mot-de-passe/', AgentReinitialisationView.as_view(), name='agent-reinitialiser-mot-de-passe'),

    path('gestion-utilisateurs/clients/', ClientListView.as_view(), name='client-list'),
    path('gestion-utilisateurs/clients/<int:pk>/', ClientDetailView.as_view(), name='client-detail'),
    path('gestion-utilisateurs/clients/<int:pk>/desactiver/', ClientDesactivationView.as_view(), name='client-desactiver'),
    path('gestion-utilisateurs/clients/<int:pk>/reinitialiser-mot-de-passe/', ClientReinitialisationView.as_view(), name='client-reinitialiser-mot-de-passe'),

    path('gestion-utilisateurs/administrateurs/', AdministrateurListCreateView.as_view(), name='administrateur-list-create'),
    path('gestion-utilisateurs/administrateurs/<int:pk>/', AdministrateurDetailView.as_view(), name='administrateur-detail'),
    path('gestion-utilisateurs/administrateurs/<int:pk>/desactiver/', AdministrateurDesactivationView.as_view(), name='administrateur-desactiver'),
    path('gestion-utilisateurs/administrateurs/<int:pk>/reinitialiser-mot-de-passe/', AdministrateurReinitialisationView.as_view(), name='administrateur-reinitialiser-mot-de-passe'),
]