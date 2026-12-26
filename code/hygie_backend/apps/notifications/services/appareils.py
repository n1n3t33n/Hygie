"""
Appareils qui reçoivent les notifications push (jetons FCM remis par l'application mobile).

  A1 — l'application enregistre son jeton après la connexion et à chaque rafraîchissement
       du jeton par Firebase ; un jeton déjà connu est mis à jour (plateforme, date de
       dernière présentation). S'il appartenait à un autre compte (téléphone partagé, autre
       compte connecté), il passe au compte courant : l'ancien ne reçoit plus rien ;
  A2 — au plus MAX_APPAREILS_PAR_UTILISATEUR appareils par compte : au-delà, les moins
       récemment vus sont retirés (protège l'envoi contre une accumulation de jetons) ;
  A3 — l'application retire son jeton à la déconnexion ; seulement les siens.
"""
from django.db import transaction
from django.utils import timezone
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy

from apps.comptes.services.exceptions import ErreurMetier
from apps.notifications.models import AppareilNotification, Plateforme
from apps.notifications.models.appareil import LONGUEUR_MAX_JETON

MAX_APPAREILS_PAR_UTILISATEUR = 10

MESSAGE_JETON_VIDE = gettext_lazy("Le jeton de l'appareil est obligatoire.")
MESSAGE_JETON_LONG = format_lazy(
    gettext_lazy("Le jeton ne doit pas dépasser {maximum} caractères."), maximum=LONGUEUR_MAX_JETON,
)
MESSAGE_PLATEFORME = format_lazy(
    gettext_lazy("Plateforme invalide. Valeurs possibles : {valeurs}."),
    valeurs=', '.join(Plateforme.values),
)


def appareils_de(utilisateur):
    return AppareilNotification.objects.filter(utilisateur=utilisateur)


def _jeton_valide(jeton):
    texte = (jeton or '').strip()
    if not texte:
        raise ErreurMetier(MESSAGE_JETON_VIDE, champ='jeton')
    if len(texte) > LONGUEUR_MAX_JETON:
        raise ErreurMetier(MESSAGE_JETON_LONG, champ='jeton')
    return texte


def _limiter_appareils(utilisateur):
    """A2 : ne garde que les appareils les plus récemment vus."""
    en_trop = list(
        appareils_de(utilisateur).order_by('-vu_le', '-pk')
        .values_list('pk', flat=True)[MAX_APPAREILS_PAR_UTILISATEUR:]
    )
    if en_trop:
        AppareilNotification.objects.filter(pk__in=en_trop).delete()


def enregistrer_appareil(utilisateur, jeton, plateforme):
    """A1 et A2 : retourne (appareil, cree) ; `cree` est faux si le jeton était déjà connu."""
    texte = _jeton_valide(jeton)
    if plateforme not in Plateforme.values:
        raise ErreurMetier(MESSAGE_PLATEFORME, champ='plateforme')
    with transaction.atomic():
        appareil, cree = AppareilNotification.objects.update_or_create(
            jeton=texte,
            defaults={'utilisateur': utilisateur, 'plateforme': plateforme, 'vu_le': timezone.now()},
        )
        _limiter_appareils(utilisateur)
    return appareil, cree


def retirer_appareil(appareil):
    """A3 : l'appareil (déjà restreint aux siens par l'appelant) ne reçoit plus de push."""
    appareil.delete()
