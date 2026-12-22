from django.urls import path

from apps.missions.views.missions import (
    AgentListView,
    MissionDemarrerView,
    MissionDetailView,
    MissionListCreateView,
    MissionTerminerView,
    ReservationsAPlanifierView,
)
from apps.missions.views.tournees import TourneeDetailView, TourneeListCreateView

app_name = 'missions'

urlpatterns = [
    path('agents/', AgentListView.as_view(), name='agent-list'),
    path('tournees/', TourneeListCreateView.as_view(), name='tournee-list-create'),
    path('tournees/<int:pk>/', TourneeDetailView.as_view(), name='tournee-detail'),
    path('missions/', MissionListCreateView.as_view(), name='mission-list-create'),
    path('missions/<int:pk>/', MissionDetailView.as_view(), name='mission-detail'),
    path('missions/<int:pk>/demarrer/', MissionDemarrerView.as_view(), name='mission-demarrer'),
    path('missions/<int:pk>/terminer/', MissionTerminerView.as_view(), name='mission-terminer'),
    path(
        'reservations-a-planifier/', ReservationsAPlanifierView.as_view(),
        name='reservations-a-planifier',
    ),
]
