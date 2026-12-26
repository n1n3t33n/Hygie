"""
Règles de gestion de l'entité Signalement (Réf. 44, décisions provisoires du 22/12/2026) :
  E3 — le type est déduit de l'auteur, jamais lu dans la requête : Client propriétaire de la
       réservation -> « client » ; Agent affecté à la mission ou Chef d'équipe créateur de sa
       tournée -> « agent ». La mission d'un autre est traitée comme inexistante ;
  E4 — signalement possible dès le démarrage de la mission, y compris après sa fin ;
       description obligatoire (non vide après suppression des espaces), 2000 caractères max ;
  E5 — un signalement n'est ni modifiable ni supprimable (aucune fonction de ce type ici) ;
  notifications (24/12/2026) — un signalement prévient les Administrateurs habilités
       (voir services/notifications.py).
"""
from django.db import transaction
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy

from apps.evaluations.models import Signalement, TypeSignalement
from apps.reservations.services.exceptions import ErreurMetier

from . import notifications
from .acces import ROLES_AGENTS, evaluations_accessibles, missions_concernees

LONGUEUR_MAX_DESCRIPTION = 2000

MESSAGE_MISSION_INCONNUE = gettext_lazy("Mission introuvable.")
MESSAGE_MISSION_NON_DEMARREE = gettext_lazy(
    "Un signalement n'est possible qu'à partir du démarrage de la mission."
)
MESSAGE_DESCRIPTION_VIDE = gettext_lazy("La description est obligatoire.")
MESSAGE_DESCRIPTION_LONGUE = format_lazy(
    gettext_lazy("La description ne doit pas dépasser {maximum} caractères."),
    maximum=LONGUEUR_MAX_DESCRIPTION,
)
MESSAGE_AUTEUR_REFUSE = gettext_lazy(
    "Seuls les Clients et les Agents peuvent faire un signalement."
)


def signalements_accessibles(utilisateur):
    """Signalements visibles par l'utilisateur (voir services.acces)."""
    return evaluations_accessibles(
        utilisateur, Signalement.objects.all(), 'evaluations.view_signalement',
    )


def deduire_type(utilisateur, mission):
    """E3 : type du signalement d'après l'auteur ; ErreurMetier si la mission ne le concerne pas."""
    role = utilisateur.get_role()
    if role not in ('client',) + ROLES_AGENTS:
        raise ErreurMetier(MESSAGE_AUTEUR_REFUSE)
    if not missions_concernees(utilisateur).filter(pk=mission.pk).exists():
        raise ErreurMetier(MESSAGE_MISSION_INCONNUE, champ='mission')
    return TypeSignalement.CLIENT if role == 'client' else TypeSignalement.AGENT


def _description_valide(description):
    texte = (description or '').strip()
    if not texte:
        raise ErreurMetier(MESSAGE_DESCRIPTION_VIDE, champ='description')
    if len(texte) > LONGUEUR_MAX_DESCRIPTION:
        raise ErreurMetier(MESSAGE_DESCRIPTION_LONGUE, champ='description')
    return texte


def creer_signalement(utilisateur, mission, description):
    """E3 + E4 : crée le signalement sur une mission démarrée, puis prévient l'administration."""
    type_signalement = deduire_type(utilisateur, mission)
    texte = _description_valide(description)
    if mission.demarree_le is None:
        raise ErreurMetier(MESSAGE_MISSION_NON_DEMARREE)
    with transaction.atomic():
        signalement = Signalement.objects.create(
            mission=mission, type_signalement=type_signalement, description=texte,
        )
        notifications.signalement_cree(signalement)
    return signalement
