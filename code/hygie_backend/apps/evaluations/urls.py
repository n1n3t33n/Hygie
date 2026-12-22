from django.urls import path

from apps.evaluations.views.avis import AvisDetailView, AvisListCreateView
from apps.evaluations.views.signalements import SignalementDetailView, SignalementListCreateView

app_name = 'evaluations'

urlpatterns = [
    path('avis/', AvisListCreateView.as_view(), name='avis-list-create'),
    path('avis/<int:pk>/', AvisDetailView.as_view(), name='avis-detail'),
    path('signalements/', SignalementListCreateView.as_view(), name='signalement-list-create'),
    path('signalements/<int:pk>/', SignalementDetailView.as_view(), name='signalement-detail'),
]
