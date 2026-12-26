"""
Règles de gestion de l'exécution d'une mission (cas d'utilisation « Réaliser un lavage »).

Décisions provisoires du 22/12/2026 :
  acteurs — un agent affecté à la mission ou le Chef de la tournée ;
  M5 démarrer — la mission est planifiée (RG7) ; la photo avant est obligatoire (RG2) ; on ne
       démarre pas avant le jour de la réservation ; la réservation doit encore être
       « confirmée » (annulée entre-temps, elle refuse) ; demarree_le = maintenant ;
  M6 terminer — la mission est en cours (RG7) ; la photo après est obligatoire (RG2) ;
       terminee_le = maintenant ET la réservation passe à « terminée » dans la même
       transaction : si elle refuse, rien n'est enregistré ;
  photos — 10 Mo au plus (TAILLE_MAX_PHOTO, relevée de 5 à 10 Mo par la décision du
       22/12/2026) ; la validité d'image est contrôlée par la couche API (champ ImageField) ;
       la photo est ensuite redressée et réduite avant enregistrement (services/photos.py,
       décision du 24/12/2026).
  notifications (24/12/2026) — le Client est prévenu du démarrage et de la fin (invitation
       à laisser un avis), voir services/notifications.py.
Les dates sont comparées en jour local (Africa/Abidjan).
"""
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext

from apps.missions.models import Mission, StatutMission
from apps.reservations.models import StatutReservation
from apps.reservations.services.exceptions import ErreurMetier
from apps.reservations.services.reservations import terminer_reservation

from . import notifications
from .exceptions import ActionNonAutorisee
from .photos import preparer_photo

TAILLE_MAX_PHOTO = 10 * 1024 * 1024  # 10 Mo


def peut_executer(mission, utilisateur):
    """Vrai pour un agent affecté à la mission ou pour le Chef de sa tournée."""
    agent = getattr(utilisateur, 'agent', None)
    if agent is None:
        return False
    return mission.tournee.createur_id == agent.pk or mission.agents.filter(pk=agent.pk).exists()


def _verifier_photo(photo, champ):
    """RG2 : photo obligatoire, 10 Mo au plus (TAILLE_MAX_PHOTO)."""
    if not photo:
        raise ErreurMetier(gettext("Une photo est obligatoire."), champ=champ)
    if photo.size > TAILLE_MAX_PHOTO:
        raise ErreurMetier(
            gettext(
                "La photo dépasse la taille maximale de {taille} Mo."
            ).format(taille=TAILLE_MAX_PHOTO // (1024 * 1024)),
            champ=champ,
        )


def _relire_verrouillee(mission, utilisateur):
    """Relit la mission sous verrou après avoir contrôlé l'acteur."""
    if not peut_executer(mission, utilisateur):
        raise ActionNonAutorisee(
            gettext("Seuls les agents de la mission et le Chef de sa tournée peuvent l'exécuter.")
        )
    return Mission.objects.select_for_update().select_related('reservation', 'tournee').get(
        pk=mission.pk,
    )


def demarrer_mission(mission, *, utilisateur, photo_avant):
    """M5 : planifiée -> en cours, avec la photo avant (RG2, RG7)."""
    with transaction.atomic():
        courante = _relire_verrouillee(mission, utilisateur)
        if courante.statut != StatutMission.PLANIFIEE:
            raise ErreurMetier(
                gettext(
                    "Seule une mission planifiée peut être démarrée (état actuel : {etat})."
                ).format(etat=courante.statut.label.lower())
            )
        reservation = courante.reservation
        if reservation.statut != StatutReservation.CONFIRMEE:
            raise ErreurMetier(
                gettext(
                    "La mission ne peut pas démarrer : sa réservation n'est plus confirmée "
                    "(statut actuel : {statut})."
                ).format(statut=reservation.get_statut_display().lower())
            )
        if timezone.localdate() < reservation.date_reservation:
            raise ErreurMetier(
                gettext(
                    "La mission ne peut pas démarrer avant le jour de la réservation "
                    "({date_reservation})."
                ).format(date_reservation=reservation.date_reservation.strftime('%d/%m/%Y'))
            )
        _verifier_photo(photo_avant, 'photo_avant')
        courante.photo_avant = preparer_photo(photo_avant, 'photo_avant')
        courante.demarree_le = timezone.now()
        courante.save(update_fields=['photo_avant', 'demarree_le'])
        notifications.mission_demarree(courante)
    return courante


def terminer_mission(mission, *, utilisateur, photo_apres):
    """M6 : en cours -> terminée, et la réservation passe à « terminée » (RG2, RG7)."""
    with transaction.atomic():
        courante = _relire_verrouillee(mission, utilisateur)
        if courante.statut != StatutMission.EN_COURS:
            raise ErreurMetier(
                gettext(
                    "Seule une mission en cours peut être terminée (état actuel : {etat})."
                ).format(etat=courante.statut.label.lower())
            )
        _verifier_photo(photo_apres, 'photo_apres')
        photo_preparee = preparer_photo(photo_apres, 'photo_apres')
        # Avant l'écriture de la photo : si la réservation refuse, rien n'est enregistré.
        terminer_reservation(courante.reservation)
        courante.photo_apres = photo_preparee
        courante.terminee_le = timezone.now()
        courante.save(update_fields=['photo_apres', 'terminee_le'])
        notifications.mission_terminee(courante)
    return courante
