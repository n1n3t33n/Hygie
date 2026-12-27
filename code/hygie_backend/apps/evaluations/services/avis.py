"""
Règles de gestion de l'entité Avis (Réf. 43, décisions provisoires du 22/12/2026) :
  E1 (RG9) — seul le Client propriétaire de la réservation de la mission dépose un avis, et
             seulement une fois la mission terminée ; un seul avis par mission ; note entière
             de 1 à 5 ; commentaire facultatif ;
  E2       — un avis n'est pas supprimable (aucune fonction de ce type ici) ; il n'est
             modifiable que dans les conditions de E6 (décision du 22/12/2026) ;
  E6       — le Client auteur modifie la note et le commentaire de son avis pendant
             DELAI_MODIFICATION_AVIS après sa création, tant que l'avis n'est pas masqué ;
  E7       — modération : l'Administrateur habilité masque ou réaffiche un avis. Un avis masqué
             reste visible de l'Administrateur et de son auteur, mais disparaît pour les agents
             et chefs d'équipe, et il n'est plus modifiable.
"""
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy

from apps.evaluations.models import Avis
from apps.reservations.services.exceptions import ErreurMetier

from .acces import ROLES_AGENTS, evaluations_accessibles

DELAI_MODIFICATION_AVIS = timedelta(hours=48)
LONGUEUR_MAX_MOTIF = 255
NOTE_MIN = 1
NOTE_MAX = 5

MESSAGE_NOTE = format_lazy(
    gettext_lazy("La note doit être un entier compris entre {minimum} et {maximum}."),
    minimum=NOTE_MIN, maximum=NOTE_MAX,
)
MESSAGE_MISSION_INCONNUE = gettext_lazy("Mission introuvable.")
MESSAGE_MISSION_NON_TERMINEE = gettext_lazy(
    "Vous ne pouvez donner votre avis qu'une fois la mission terminée."
)
MESSAGE_DOUBLON = gettext_lazy("Un avis a déjà été déposé pour cette mission.")
MESSAGE_AVIS_INCONNU = gettext_lazy("Avis introuvable.")
MESSAGE_RIEN_A_MODIFIER = gettext_lazy("Indiquez la note ou le commentaire à modifier.")
MESSAGE_DELAI_ECOULE = gettext_lazy(
    "Cet avis ne peut plus être modifié : le délai de 48 heures est écoulé."
)
MESSAGE_AVIS_MASQUE = gettext_lazy("Cet avis a été masqué : il ne peut plus être modifié.")
MESSAGE_MOTIF_LONG = format_lazy(
    gettext_lazy("Le motif ne doit pas dépasser {maximum} caractères."), maximum=LONGUEUR_MAX_MOTIF,
)


def avis_accessibles(utilisateur):
    """
    Avis visibles par l'utilisateur (voir services.acces). E7 : les avis masqués sont exclus
    pour les agents et chefs d'équipe ; l'Administrateur et l'auteur les voient encore.
    """
    visibles = evaluations_accessibles(utilisateur, Avis.objects.all(), 'evaluations.view_avis')
    if utilisateur.get_role() in ROLES_AGENTS:
        return visibles.filter(masque=False)
    return visibles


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


def _verifier_modifiable(avis, client):
    """E6 : auteur de l'avis, avis non masqué, délai de 48 h non écoulé."""
    if avis.mission.reservation.client_id != client.pk:
        raise ErreurMetier(MESSAGE_AVIS_INCONNU)
    if avis.masque:
        raise ErreurMetier(MESSAGE_AVIS_MASQUE)
    if timezone.now() - avis.cree_le > DELAI_MODIFICATION_AVIS:
        raise ErreurMetier(MESSAGE_DELAI_ECOULE)


def modifier_avis(client, avis, **champs):
    """
    E6 : modifie la note et/ou le commentaire de l'avis du Client, 48 h après sa création au
    plus. Seuls `note` et `commentaire` sont pris en compte ; au moins l'un des deux est requis.
    """
    modifications = {nom: champs[nom] for nom in ('note', 'commentaire') if nom in champs}
    if not modifications:
        raise ErreurMetier(MESSAGE_RIEN_A_MODIFIER)
    if 'note' in modifications and not _note_valide(modifications['note']):
        raise ErreurMetier(MESSAGE_NOTE, champ='note')
    if 'commentaire' in modifications:
        modifications['commentaire'] = modifications['commentaire'] or ''
    with transaction.atomic():
        # Verrou : une modération simultanée ne doit pas être écrasée.
        courant = Avis.objects.select_for_update().select_related('mission__reservation').get(pk=avis.pk)
        _verifier_modifiable(courant, client)
        for nom, valeur in modifications.items():
            setattr(courant, nom, valeur)
        courant.modifie_le = timezone.now()
        courant.save(update_fields=[*modifications, 'modifie_le'])
    return courant


def masquer_avis(avis, motif=None):
    """
    E7 : masque l'avis. Le motif est facultatif (255 caractères) ; absent (None), il conserve
    celui d'un masquage précédent. Masquer un avis déjà masqué garde sa date de masquage.
    """
    if motif is not None:
        motif = motif.strip()
        if len(motif) > LONGUEUR_MAX_MOTIF:
            raise ErreurMetier(MESSAGE_MOTIF_LONG, champ='motif')
        avis.motif_masquage = motif
    avis.masque = True
    avis.masque_le = avis.masque_le or timezone.now()
    avis.save(update_fields=['masque', 'masque_le', 'motif_masquage'])
    return avis


def afficher_avis(avis):
    """E7 : réaffiche un avis masqué et efface les traces du masquage."""
    avis.masque = False
    avis.masque_le = None
    avis.motif_masquage = ''
    avis.save(update_fields=['masque', 'masque_le', 'motif_masquage'])
    return avis
