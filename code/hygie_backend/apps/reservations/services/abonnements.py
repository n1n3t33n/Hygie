"""
Règles de gestion de l'entité Abonnement (cas d'utilisation « Souscrire un abonnement »).

Décisions appliquées (validées le 18/10/2026, le 19/10/2026 et le 21/10/2026) :
  A1 — une fois créé, seul date_fin est modifiable (et doit rester >= date_debut) ;
  A2 — deux abonnements d'un même client ne peuvent pas se chevaucher. Les bornes sont
       INCLUSES : une période couvre tous les jours de date_debut à date_fin compris, et une
       date_fin vide signifie « sans fin ». Si l'ancien abonnement finit le 10, le suivant
       peut commencer le 11, pas le 10 ;
  date_debut >= aujourd'hui à la création (jour local d'Abidjan) ;
  aucune suppression : on met fin à un abonnement en renseignant date_fin ;
  raccourcir un abonnement qui a des réservations non annulées au-delà de la nouvelle fin
  exige l'accord explicite du demandeur : s'il accepte, ces réservations sont annulées ;
  s'il refuse, la date de fin n'est pas modifiée (la règle A3 reste toujours vraie).

Forfait mensuel (décision du 26/12/2026) :
  A4 — on souscrit une formule active (F4) pour un type de véhicule proposé (TV4) ; le nombre
       de lavages, la remise et le prix mensuel (F3) sont recopiés et figés sur l'abonnement ;
  les lavages compris doivent être de ce type ; quota et paiement du mois : services/forfaits.py.
"""
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext, ngettext

from apps.reservations.models import Abonnement

from . import formules as regles_formules
from . import reservations as service_reservations
from . import types_vehicule as regles_types
from .exceptions import AnnulationAConfirmer, ErreurMetier
from .verrous import verrouiller_client


def _formater(date):
    return date.strftime('%d/%m/%Y')


def abonnements_accessibles(utilisateur):
    """
    Abonnements qu'un utilisateur a le droit de voir :
      - Client         : uniquement les siens ;
      - Administrateur : tous (l'accès effectif reste soumis aux permissions Django,
                         vérifiées par la couche API) ;
      - tout autre cas : aucun.
    """
    role = utilisateur.get_role()
    if role == 'client':
        return Abonnement.objects.filter(client=utilisateur.client)
    if role == 'administrateur':
        return Abonnement.objects.all()
    return Abonnement.objects.none()


def _verifier_non_chevauchement(client_pk, date_debut, date_fin, champ, exclure_pk=None):
    """
    A2, bornes incluses. Deux périodes [d1, f1] et [d2, f2] se chevauchent si
    d1 <= f2 ET d2 <= f1, une fin vide valant « sans fin ».
    """
    autres = Abonnement.objects.filter(client_id=client_pk)
    if exclure_pk is not None:
        autres = autres.exclude(pk=exclure_pk)
    if date_fin is not None:
        autres = autres.filter(date_debut__lte=date_fin)
    autres = autres.filter(Q(date_fin__isnull=True) | Q(date_fin__gte=date_debut))
    en_conflit = autres.order_by('date_debut').first()
    if en_conflit is not None:
        fin = _formater(en_conflit.date_fin) if en_conflit.date_fin else 'sans fin'
        raise ErreurMetier(
            gettext(
                "Cette période chevauche un autre abonnement de ce client (du {debut} au {fin})."
            ).format(debut=_formater(en_conflit.date_debut), fin=fin),
            champ=champ,
        )


def verifier_souscription(*, client, formule, type_vehicule, date_debut, date_fin=None):
    """
    Règles de la souscription (dates, A2, A4), sans rien enregistrer : utilisée sous verrou par
    creer_abonnement, et telle quelle par le formulaire de l'admin Django.
    """
    if date_debut < timezone.localdate():
        raise ErreurMetier(
            gettext(
                "La date de début ne peut pas être antérieure à aujourd'hui."
            ), champ='date_debut',
        )
    if date_fin is not None and date_fin < date_debut:
        raise ErreurMetier(
            gettext(
                "La date de fin ne peut pas être antérieure à la date de début."
            ), champ='date_fin',
        )
    _verifier_non_chevauchement(client.pk, date_debut, date_fin, champ='date_debut')
    regles_formules.verifier_formule_active(formule)
    regles_types.verifier_type_propose(type_vehicule)


def creer_abonnement(*, client, formule, type_vehicule, date_debut, date_fin=None):
    """Souscription (A4) : les valeurs du forfait sont recopiées et figées."""
    with transaction.atomic():
        verrouiller_client(client.pk)
        verifier_souscription(
            client=client, formule=formule, type_vehicule=type_vehicule,
            date_debut=date_debut, date_fin=date_fin,
        )
        return Abonnement.objects.create(
            client=client,
            formule=formule,
            type_vehicule=type_vehicule,
            lavages_par_mois=formule.lavages_par_mois,
            remise=formule.remise,
            prix_mensuel=regles_formules.calculer_prix_mensuel(
                lavages_par_mois=formule.lavages_par_mois,
                remise=formule.remise,
                prix_lavage=type_vehicule.prix,
            ),
            date_debut=date_debut,
            date_fin=date_fin,
        )


def _traiter_reservations_hors_periode(abonnement, nouvelle_fin, annuler_reservations,
                                       acteur_est_admin):
    """
    Réservations non annulées de l'abonnement situées après la nouvelle fin :
      - réponse absente -> AnnulationAConfirmer (on demande au demandeur) ;
      - réponse non     -> refus, rien n'est modifié ;
      - réponse oui     -> annulation de chacune ; si une seule ne peut pas être annulée
                           (ex. veille dépassée pour un Client, ou déjà terminée), tout est
                           refusé et rien n'est modifié.
    """
    concernees = service_reservations.reservations_apres_fin_abonnement(abonnement, nouvelle_fin)
    if not concernees:
        return
    nombre = len(concernees)
    if annuler_reservations is None:
        raise AnnulationAConfirmer(
            ngettext(
                "{nombre} réservation de cet abonnement est prévue après le {date}. "
                "Voulez-vous aussi l’annuler ?",
                "{nombre} réservations de cet abonnement sont prévues après le {date}. "
                "Voulez-vous aussi les annuler ?",
                nombre,
            ).format(nombre=nombre, date=_formater(nouvelle_fin)),
            concernees,
        )
    if annuler_reservations is False:
        raise ErreurMetier(
            ngettext(
                "La date de fin n'a pas été modifiée : {nombre} réservation reste prévue "
                "après le {date} et vous avez choisi de ne pas l’annuler.",
                "La date de fin n'a pas été modifiée : {nombre} réservations restent prévues "
                "après le {date} et vous avez choisi de ne pas les annuler.",
                nombre,
            ).format(nombre=nombre, date=_formater(nouvelle_fin)),
            champ='date_fin',
        )
    for reservation in concernees:
        try:
            service_reservations.annuler_reservation(reservation, acteur_est_admin=acteur_est_admin)
        except ErreurMetier as erreur:
            raise ErreurMetier(
                gettext(
                    "La date de fin n'a pas été modifiée : la réservation du {date} "
                    "({creneau}) ne peut pas être annulée. {message}"
                ).format(
                    date=_formater(reservation.date_reservation),
                    creneau=reservation.get_creneau_display(),
                    message=erreur.message,
                ),
                champ='date_fin',
            )


def modifier_date_fin(abonnement, date_fin, *, annuler_reservations=None, acteur_est_admin=False):
    """
    A1 : seule date_fin change. None est accepté (abonnement de nouveau sans fin) ; dans tous
    les cas la nouvelle période est revérifiée contre les autres abonnements du client, et
    les réservations rattachées qui sortiraient de la période sont traitées selon la réponse
    du demandeur (voir _traiter_reservations_hors_periode).
    """
    if date_fin is not None and date_fin < abonnement.date_debut:
        raise ErreurMetier(
            gettext(
                "La date de fin ne peut pas être antérieure à la date de début."
            ), champ='date_fin',
        )
    with transaction.atomic():
        verrouiller_client(abonnement.client_id)
        courant = Abonnement.objects.select_for_update().get(pk=abonnement.pk)
        if date_fin == courant.date_fin:
            return courant
        _verifier_non_chevauchement(
            abonnement.client_id, abonnement.date_debut, date_fin,
            champ='date_fin', exclure_pk=abonnement.pk,
        )
        if date_fin is not None:
            _traiter_reservations_hors_periode(
                courant, date_fin, annuler_reservations, acteur_est_admin,
            )
        courant.date_fin = date_fin
        courant.save(update_fields=['date_fin'])
    abonnement.date_fin = date_fin
    return courant

def verifier_fin_par_administrateur(abonnement, date_fin):
    """
    Nouvelle fin saisie dans le back-office, sans rien enregistrer : mêmes règles que
    modifier_date_fin, mais le formulaire de l'admin ne peut pas poser la question des
    réservations à annuler : il refuse tant qu'il en reste après la nouvelle fin. À appeler dans
    une transaction (la page de l'admin en est une) : le client est verrouillé dès ici.
    """
    verrouiller_client(abonnement.client_id)
    if date_fin is not None and date_fin < abonnement.date_debut:
        raise ErreurMetier(
            gettext(
                "La date de fin ne peut pas être antérieure à la date de début."
            ), champ='date_fin',
        )
    _verifier_non_chevauchement(
        abonnement.client_id, abonnement.date_debut, date_fin,
        champ='date_fin', exclure_pk=abonnement.pk,
    )
    if date_fin is not None:
        restantes = service_reservations.reservations_apres_fin_abonnement(abonnement, date_fin)
        if restantes:
            raise ErreurMetier(
                gettext(
                    "{nombre} réservation(s) de cet abonnement sont prévues après le {date} : "
                    "annulez-les d'abord, ou mettez fin à l'abonnement depuis l'application, "
                    "qui propose de les annuler."
                ).format(nombre=len(restantes), date=_formater(date_fin)),
                champ='date_fin',
            )
