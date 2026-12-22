from django.urls import path

from apps.paiements.views.paiements import PaiementDetailView, PaiementListCreateView
from apps.paiements.views.remboursements import RemboursementDetailView, RemboursementListCreateView
from apps.paiements.views.tarifs import TarifDetailView, TarifListCreateView

app_name = 'paiements'

urlpatterns = [
    path('tarifs/', TarifListCreateView.as_view(), name='tarif-list-create'),
    path('tarifs/<int:pk>/', TarifDetailView.as_view(), name='tarif-detail'),
    path('paiements/', PaiementListCreateView.as_view(), name='paiement-list-create'),
    path('paiements/<int:pk>/', PaiementDetailView.as_view(), name='paiement-detail'),
    path('remboursements/', RemboursementListCreateView.as_view(), name='remboursement-list-create'),
    path('remboursements/<int:pk>/', RemboursementDetailView.as_view(), name='remboursement-detail'),
]
