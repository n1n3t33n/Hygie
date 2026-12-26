from rest_framework import generics

from apps.comptes.permissions import LecturePubliqueEcritureAdmin
from apps.reservations.models import FormuleAbonnement, TypeVehicule
from apps.reservations.serializers.tarification import (
    FormuleAbonnementSerializer,
    TypeVehiculeSerializer,
)
from apps.reservations.services import formules as regles_formules
from apps.reservations.services import types_vehicule as regles_types


class _TypeVehiculeBaseView:
    serializer_class = TypeVehiculeSerializer
    permission_classes = [LecturePubliqueEcritureAdmin]
    # Sert à DjangoModelPermissions pour déduire les permissions *_typevehicule.
    queryset = TypeVehicule.objects.all()

    def get_queryset(self):
        return regles_types.types_visibles(self.request.user)


class TypeVehiculeListCreateView(_TypeVehiculeBaseView, generics.ListCreateAPIView):
    """
    GET  /api/reservations/types-vehicule/ — types proposés et leur prix, sans connexion (tous
                                             les types pour un administrateur ayant
                                             view_typevehicule), triés par nom
    POST /api/reservations/types-vehicule/ — créer un type (permission add_typevehicule)
    """
    pagination_class = None


class TypeVehiculeDetailView(_TypeVehiculeBaseView, generics.RetrieveUpdateAPIView):
    """
    GET       /api/reservations/types-vehicule/<pk>/ — public pour un type proposé
    PUT/PATCH /api/reservations/types-vehicule/<pk>/ — renommer, changer le prix ou désactiver
                                                       (change_typevehicule)
    Pas de DELETE : un type se désactive, il ne s'efface pas (TV3). Un nouveau prix ne
    s'applique qu'aux réservations et abonnements créés ensuite.
    """
    http_method_names = ['get', 'put', 'patch', 'head', 'options']


class _FormuleBaseView:
    serializer_class = FormuleAbonnementSerializer
    permission_classes = [LecturePubliqueEcritureAdmin]
    queryset = FormuleAbonnement.objects.all()

    def get_queryset(self):
        return regles_formules.formules_visibles(self.request.user)

    def get_serializer_context(self):
        # Types proposés chargés une fois pour toute la liste (prix_par_type, sans N+1).
        contexte = super().get_serializer_context()
        contexte['types_proposes'] = list(regles_types.types_proposes())
        return contexte


class FormuleAbonnementListCreateView(_FormuleBaseView, generics.ListCreateAPIView):
    """
    GET  /api/reservations/formules-abonnement/ — formules actives et leur prix mensuel par type
                                                  de véhicule, sans connexion (toutes pour un
                                                  administrateur ayant view_formuleabonnement)
    POST /api/reservations/formules-abonnement/ — créer une formule (add_formuleabonnement)
    """
    pagination_class = None


class FormuleAbonnementDetailView(_FormuleBaseView, generics.RetrieveUpdateAPIView):
    """
    GET       /api/reservations/formules-abonnement/<pk>/ — public pour une formule active
    PUT/PATCH /api/reservations/formules-abonnement/<pk>/ — modifier ou désactiver
                                                            (change_formuleabonnement)
    Pas de DELETE (F4). Les abonnements déjà souscrits gardent leurs valeurs figées.
    """
    http_method_names = ['get', 'put', 'patch', 'head', 'options']
