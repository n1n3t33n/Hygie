from django.urls import path

from apps.comptes.views.gestion_utilisateurs import (
    AdministrateurDesactivationView, AdministrateurDetailView, AdministrateurListCreateView,
    AgentDesactivationView, AgentDetailView, AgentListCreateView,
    ClientDesactivationView, ClientDetailView, ClientListView,
)
from apps.comptes.views.inscription import ClientInscriptionView
from apps.comptes.views.mot_de_passe import ChangementMotDePasseView
from apps.comptes.views.profil import ProfilCourantView
from apps.comptes.views.zones import ZoneDetailView, ZoneListCreateView

app_name = 'comptes'

urlpatterns = [
    path('zones/', ZoneListCreateView.as_view(), name='zone-list-create'),
    path('zones/<int:pk>/', ZoneDetailView.as_view(), name='zone-detail'),

    path('me/', ProfilCourantView.as_view(), name='profil-courant'),
    path('mot-de-passe/', ChangementMotDePasseView.as_view(), name='mot-de-passe'),

    path('inscription/', ClientInscriptionView.as_view(), name='client-inscription'),

    path('gestion-utilisateurs/agents/', AgentListCreateView.as_view(), name='agent-list-create'),
    path('gestion-utilisateurs/agents/<int:pk>/', AgentDetailView.as_view(), name='agent-detail'),
    path('gestion-utilisateurs/agents/<int:pk>/desactiver/', AgentDesactivationView.as_view(), name='agent-desactiver'),

    path('gestion-utilisateurs/clients/', ClientListView.as_view(), name='client-list'),
    path('gestion-utilisateurs/clients/<int:pk>/', ClientDetailView.as_view(), name='client-detail'),
    path('gestion-utilisateurs/clients/<int:pk>/desactiver/', ClientDesactivationView.as_view(), name='client-desactiver'),

    path('gestion-utilisateurs/administrateurs/', AdministrateurListCreateView.as_view(), name='administrateur-list-create'),
    path('gestion-utilisateurs/administrateurs/<int:pk>/', AdministrateurDetailView.as_view(), name='administrateur-detail'),
    path('gestion-utilisateurs/administrateurs/<int:pk>/desactiver/', AdministrateurDesactivationView.as_view(), name='administrateur-desactiver'),
]