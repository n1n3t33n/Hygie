from django.urls import path

from apps.paiements.views.tarifs import TarifDetailView, TarifListCreateView

app_name = 'paiements'

urlpatterns = [
    path('tarifs/', TarifListCreateView.as_view(), name='tarif-list-create'),
    path('tarifs/<int:pk>/', TarifDetailView.as_view(), name='tarif-detail'),
]
