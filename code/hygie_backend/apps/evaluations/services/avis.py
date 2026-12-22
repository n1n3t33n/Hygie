"""
Règles de gestion de l'entité Avis (Réf. 43, décisions provisoires du 22/12/2026) :
  E1 (RG9) — seul le Client propriétaire de la réservation de la mission dépose un avis, et
             seulement une fois la mission terminée ; un seul avis par mission ; note entière
             de 1 à 5 ; commentaire facultatif ;
  E2       — un avis n'est ni modifiable ni supprimable (aucune fonction de ce type ici).
"""
from django.db import IntegrityError, transaction

from apps.evaluations.models import Avis
from apps.reservations.services.exceptions import ErreurMetier

from .acces import evaluations_accessibles

NOTE_MIN = 1
NOTE_MAX = 5

MESSAGE_NOTE = f"La note doit être un entier compris entre {NOTE_MIN} et {NOTE_MAX}."
MESSAGE_MISSION_INCONNUE = "Mission introuvable."
MESSAGE_MISSION_NON_TERMINEE = "Vous ne pouvez donner votre avis qu'une fois la mission terminée."
MESSAGE_DOUBLON = "Un avis a déjà été déposé pour cette mission."


def avis_accessibles(utilisateur):
    """Avis visibles par l'utilisateur (voir services.acces)."""
    return evaluations_accessibles(utilisateur, Avis.objects.all(), 'evaluations.view_avis')


def _note_valide(note):
    # bool est un sous-type de int : True ne doit pas passer pour la note 1.
    return isinstance(note, int) and not isinstance(note, bool) and NOTE_MIN <= note <= NOTE_MAX


def deposer_avis(client, mission, note, commentaire=''):
    """E1 : dépose l'avis du Client sur sa mission terminée (une seule fois)."""
    if mission.reservation.client_id != client.pk:
        # La mission d'un autre est traitée comme inexistante.
        raise ErreurMetier(MESSAGE_MISSION_INCONNUE, champ='mission')
    if not _note_valide(note):
        raise ErreurMetier(MESSAGE_NOTE, champ='note')
    if mission.terminee_le is None:
        raise ErreurMetier(MESSAGE_MISSION_NON_TERMINEE)
    if Avis.objects.filter(mission=mission).exists():
        raise ErreurMetier(MESSAGE_DOUBLON)
    try:
        with transaction.atomic():
            return Avis.objects.create(mission=mission, note=note, commentaire=commentaire or '')
    except IntegrityError:
        # Dépôt simultané : la contrainte OneToOne a tranché.
        raise ErreurMetier(MESSAGE_DOUBLON)
