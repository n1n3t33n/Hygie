"""
Sessions (jetons JWT) et activation des comptes.

Décision du 22/12/2026 : changer de mot de passe ou désactiver un compte ferme toutes ses
sessions ouvertes. Les jetons de rafraîchissement déjà émis sont mis en liste noire (app
token_blacklist de simplejwt) ; un jeton d'accès en cours reste valable jusqu'à son
expiration (60 minutes au plus, ACCESS_TOKEN_LIFETIME), sauf pour un compte désactivé, que
simplejwt refuse aussitôt (CHECK_USER_IS_ACTIVE).
"""
from django.db import transaction
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken


def revoquer_jetons(utilisateur):
    """Met en liste noire tous les jetons de rafraîchissement encore valides de l'utilisateur."""
    jetons = OutstandingToken.objects.filter(user=utilisateur, blacklistedtoken__isnull=True)
    BlacklistedToken.objects.bulk_create(
        [BlacklistedToken(token=jeton) for jeton in jetons], ignore_conflicts=True,
    )


def changer_activation(utilisateur, actif):
    """Active ou désactive le compte ; une désactivation ferme aussi ses sessions."""
    with transaction.atomic():
        utilisateur.is_active = actif
        utilisateur.save(update_fields=['is_active'])
        if not actif:
            revoquer_jetons(utilisateur)
    return utilisateur
