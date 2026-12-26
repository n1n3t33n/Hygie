from django.shortcuts import get_object_or_404
from django.utils.translation import gettext
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, permissions, status
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.comptes.api_erreurs import ConflitMetier
from apps.comptes.services.exceptions import ErreurMetier
from apps.notifications.models import AppareilNotification, Notification
from apps.notifications.permissions import PeutUtiliserNotifications
from apps.notifications.serializers.notifications import (
    AppareilSerializer, NombreSerializer, NotificationSerializer,
)
from apps.notifications.services import appareils as service_appareils
from apps.notifications.services import notifications as service_notifications

PERMISSIONS = [permissions.IsAuthenticated, PeutUtiliserNotifications]
VALEURS_VRAI = ('true', '1')
VALEURS_FAUX = ('false', '0')


class PaginationNotifications(PageNumberPagination):
    """Pagination propre à la liste des notifications (aucune pagination globale)."""
    page_size = 20


def _filtre_non_lues(parametres):
    """?non_lues=true|false (ou 1|0) ; absent = toutes ; autre valeur -> 400."""
    valeur = parametres.get('non_lues')
    if valeur is None or valeur == '':
        return False
    if valeur.lower() in VALEURS_VRAI + VALEURS_FAUX:
        return valeur.lower() in VALEURS_VRAI
    raise ValidationError({'non_lues': [gettext("Valeur invalide : true ou false est attendu.")]})


class NotificationListView(generics.ListAPIView):
    """GET /api/notifications/ — mes notifications, les plus récentes d'abord, 20 par page."""
    serializer_class = NotificationSerializer
    permission_classes = PERMISSIONS
    pagination_class = PaginationNotifications

    def get_queryset(self):
        # drf-spectacular génère le schéma Swagger sans utilisateur réel.
        if getattr(self, 'swagger_fake_view', False):
            return Notification.objects.none()
        return service_notifications.notifications_de(
            self.request.user, non_lues=_filtre_non_lues(self.request.query_params),
        )

    @extend_schema(parameters=[OpenApiParameter(
        'non_lues', OpenApiTypes.BOOL, description="true : seulement les notifications non lues.",
    )])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class NotificationLireView(generics.GenericAPIView):
    """POST /api/notifications/<pk>/lire/ — une notification d'un autre répond 404."""
    serializer_class = NotificationSerializer
    permission_classes = PERMISSIONS

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Notification.objects.none()
        return service_notifications.notifications_de(self.request.user)

    @extend_schema(request=None, responses=NotificationSerializer)
    def post(self, request, pk):
        notification = get_object_or_404(self.get_queryset(), pk=pk)
        notification = service_notifications.marquer_comme_lue(notification)
        return Response(self.get_serializer(notification).data)


class NotificationToutLireView(APIView):
    """POST /api/notifications/tout-lire/ — {"nombre": n} notifications marquées comme lues."""
    permission_classes = PERMISSIONS

    @extend_schema(request=None, responses=NombreSerializer)
    def post(self, request):
        return Response({'nombre': service_notifications.tout_marquer_comme_lu(request.user)})


class NotificationNonLuesView(APIView):
    """GET /api/notifications/non-lues/ — {"nombre": n} (pastille du mobile)."""
    permission_classes = PERMISSIONS

    @extend_schema(responses=NombreSerializer)
    def get(self, request):
        return Response({'nombre': service_notifications.nombre_non_lues(request.user)})


class AppareilEnregistrerView(generics.GenericAPIView):
    """
    POST /api/notifications/appareils/ — {jeton, plateforme} ; 201 si le jeton est nouveau,
    200 s'il était déjà connu (mis à jour, éventuellement repris d'un autre compte).
    """
    serializer_class = AppareilSerializer
    permission_classes = PERMISSIONS

    @extend_schema(request=AppareilSerializer, responses={201: AppareilSerializer, 200: AppareilSerializer})
    def post(self, request):
        corps = self.get_serializer(data=request.data)
        corps.is_valid(raise_exception=True)
        try:
            appareil, cree = service_appareils.enregistrer_appareil(
                request.user, corps.validated_data['jeton'], corps.validated_data['plateforme'],
            )
        except ErreurMetier as erreur:
            if erreur.champ:
                raise ValidationError({erreur.champ: [erreur.message]})
            raise ConflitMetier(erreur.message)
        code = status.HTTP_201_CREATED if cree else status.HTTP_200_OK
        return Response(self.get_serializer(appareil).data, status=code)


class AppareilRetirerView(generics.GenericAPIView):
    """DELETE /api/notifications/appareils/<jeton>/ — à la déconnexion ; 404 si ce n'est pas le mien."""
    serializer_class = AppareilSerializer
    permission_classes = PERMISSIONS

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return AppareilNotification.objects.none()
        return service_appareils.appareils_de(self.request.user)

    @extend_schema(responses={204: None})
    def delete(self, request, jeton):
        appareil = get_object_or_404(self.get_queryset(), jeton=jeton)
        service_appareils.retirer_appareil(appareil)
        return Response(status=status.HTTP_204_NO_CONTENT)
