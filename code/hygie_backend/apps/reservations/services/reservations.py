"""
Règles de gestion de l'entité Reservation (cas d'utilisation « Réserver un lavage »).

Décisions appliquées (validées le 18/10/2026 et le 21/10/2026) :
  RG1 — réservation refusée s'il n'y a pas de point d'eau au lieu du lavage ;
  lieu (22/12/2026, validé) — chaque réservation fige son lieu : zone, repère (obligatoire)
        et position GPS facultative. Sans lieu envoyé, le dernier lieu mémorisé sur le
        profil est repris ; avec un lieu envoyé, il remplace entièrement le précédent
        (zone par défaut : celle du profil). Le lieu utilisé est mémorisé sur le profil
        sauf si le client le refuse (memoriser_lieu=False) ;
  R1  — date_reservation >= demain (DELAI_MINIMUM_JOURS), sans horizon maximum ;
  RG5 — le véhicule est facultatif ; s'il est fourni, il appartient au client ;
  A3  — une réservation rattachée à un abonnement : même client, date dans la période de
        l'abonnement (bornes incluses, date_fin vide = sans fin) ;
  RG6 — un client n'a qu'une réservation non annulée par couple (date, créneau) ;
  une réservation est toujours créée « en attente » ;
  RG4 — le Client annule jusqu'à la veille incluse ; l'Administrateur annule à tout moment
        avant « terminée » ;
  confirmer : en attente -> confirmée, au plus tard le jour de la réservation (une réservation
  dont la date est dépassée ne se confirme plus) ; terminer : confirmée -> terminée, dès le
  jour de la réservation ; aucune modification après création (on annule puis on recrée) ;
  expiration (21/10/2026) : une réservation encore « en attente » le lendemain de sa date est
  annulée automatiquement, avec le motif « expiration » ; les réservations confirmées ou
  terminées ne sont jamais touchées. Chaque annulation enregistre son motif (client,
  administrateur ou expiration) ;
  notifications (24/12/2026) — le Client est prévenu quand sa réservation est confirmée,
  annulée par un administrateur ou expirée (voir services/notifications.py) ;
  prix (26/12/2026, validé) :
    PX1 — le type de véhicule est obligatoire. Avec un véhicule enregistré, c'est le sien (un
          type différent envoyé en plus est refusé) ; il doit être proposé (TV4) ;
    PX2 — le montant est le prix du type au moment de la création, puis il est figé : un
          changement de prix ne touche pas les réservations existantes ;
    PX3 — rattachée à un abonnement, la réservation doit être du type de l'abonnement. Dans la
          limite du quota du mois (services/forfaits.py), le lavage est compris : montant 0 ;
          au-delà, il est facturé au prix normal du type ;
    PX4 — un lavage compris est confirmé dès la création si son mois d'abonnement a déjà reçu
          un paiement, sinon au moment où ce mois est payé (app paiements).

Les dates sont comparées en jour local (Africa/Abidjan). Pour le créneau du soir,
date_reservation est le jour où le créneau commence.
"""
import datetime

from django.db import IntegrityError, transaction
from django.db.models import DecimalField, ExpressionWrapper, F, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.translation import gettext, gettext_lazy

from apps.comptes.services import lieu as regles_lieu
from apps.comptes.services.exceptions import ErreurMetier as ErreurMetierComptes
from apps.reservations.models import MotifAnnulation, Reservation, StatutReservation

from . import forfaits
from . import notifications
from . import types_vehicule as regles_types
from .exceptions import ErreurMetier
from .verrous import verrouiller_client

DELAI_MINIMUM_JOURS = 1            # R1 : réservation au plus tôt demain
DELAI_ANNULATION_CLIENT_JOURS = 1  # RG4 : le Client annule au plus tard la veille

MESSAGE_CRENEAU_PRIS = (
    gettext_lazy(
        "Vous avez déjà une réservation à cette date sur ce créneau. Annulez-la d'abord ou "
        "choisissez un autre créneau."
    )
)


def _formater(date):
    return date.strftime('%d/%m/%Y')


def reservations_accessibles(utilisateur):
    """
    Réservations qu'un utilisateur a le droit de voir :
      - Client         : uniquement les siennes ;
      - Administrateur : toutes (l'accès effectif reste soumis aux permissions Django,
                         vérifiées par la couche API) ;
      - tout autre cas : aucune.
    """
    role = utilisateur.get_role()
    if role == 'client':
        return Reservation.objects.filter(client=utilisateur.client)
    if role == 'administrateur':
        return Reservation.objects.all()
    return Reservation.objects.none()


def avec_soldes(queryset):
    """
    Ajoute montant_paye (somme des paiements reçus, remboursements non déduits) et
    reste_a_payer à chaque réservation, en une seule requête (pas de N+1). Le remboursement est
    un geste séparé (app paiements, R2) : il ne rouvre pas le droit de payer.
    """
    decimal = DecimalField(max_digits=12, decimal_places=2)
    montant_paye = Coalesce(Sum('paiements__montant'), Value(forfaits.ZERO), output_field=decimal)
    return queryset.annotate(
        montant_paye=montant_paye,
        reste_a_payer=ExpressionWrapper(F('montant') - montant_paye, output_field=decimal),
    )


def _verifier_abonnement(client, abonnement, date_reservation):
    """A3, sur la version la plus récente de l'abonnement (relu sous verrou)."""
    abonnement.refresh_from_db()
    if abonnement.client_id != client.pk:
        raise ErreurMetier(gettext("Cet abonnement ne vous appartient pas."), champ='abonnement')
    fin = abonnement.date_fin
    if date_reservation < abonnement.date_debut or (fin is not None and date_reservation > fin):
        periode = forfaits.decrire_periode(abonnement.date_debut, fin)
        raise ErreurMetier(
            gettext(
                "La date choisie est hors de la période de cet abonnement ({periode})."
            ).format(periode=periode),
            champ='abonnement',
        )


CHAMPS_LIEU = ('zone', 'repere', 'latitude', 'longitude')


def lieu_de_reservation(client, lieu_envoye):
    """
    Lieu du lavage : `lieu_envoye` contient seulement les champs de lieu reçus. Vide, c'est
    le dernier lieu mémorisé du profil ; sinon il remplace entièrement l'ancien (zone par
    défaut : celle du profil). Repère obligatoire, coordonnées ensemble ou aucune.
    """
    if not lieu_envoye:
        source = {champ: getattr(client, champ) for champ in CHAMPS_LIEU}
    else:
        source = {champ: lieu_envoye.get(champ) for champ in CHAMPS_LIEU}
        source['zone'] = source['zone'] or client.zone
    lieu = {**source, 'repere': regles_lieu.normaliser_repere(source['repere'])}
    if not lieu['repere']:
        raise ErreurMetier(
            gettext(
                "Indiquez le lieu du lavage : un repère (rue, portail, bâtiment, point connu)."
            ),
            champ='repere',
        )
    try:
        regles_lieu.verifier_coordonnees(lieu['latitude'], lieu['longitude'])
    except ErreurMetierComptes as erreur:
        raise ErreurMetier(erreur.message, champ=erreur.champ)
    return lieu


def _verifier_point_eau(client, point_eau_disponible):
    """RG1 : point d'eau au lieu du lavage ; sans précision, la valeur du profil."""
    if point_eau_disponible is None:
        point_eau_disponible = client.point_eau_disponible
    if not point_eau_disponible:
        raise ErreurMetier(
            gettext("Réservation impossible : aucun point d'eau n'est disponible à votre adresse.")
        )


def _memoriser_lieu(client, lieu, point_eau_disponible):
    """Le lieu utilisé devient le lieu par défaut du profil (pré-remplissage)."""
    for champ, valeur in lieu.items():
        setattr(client, champ, valeur)
    champs = list(CHAMPS_LIEU)
    if point_eau_disponible is not None:
        client.point_eau_disponible = point_eau_disponible
        champs.append('point_eau_disponible')
    client.save(update_fields=champs)


def _verifier_date_et_vehicule(client, date_reservation, vehicule):
    premiere_date = timezone.localdate() + datetime.timedelta(days=DELAI_MINIMUM_JOURS)
    if date_reservation < premiere_date:
        raise ErreurMetier(
            gettext(
                "La date de réservation doit être au plus tôt le {premiere_date}."
            ).format(premiere_date=_formater(premiere_date)),
            champ='date_reservation',
        )
    if vehicule is not None and vehicule.client_id != client.pk:
        raise ErreurMetier(gettext("Ce véhicule ne vous appartient pas."), champ='vehicule')


def _type_retenu(type_vehicule, vehicule):
    """PX1 : le type du véhicule enregistré, sinon le type choisi ; il doit être proposé."""
    if vehicule is not None:
        if type_vehicule is not None and type_vehicule.pk != vehicule.type_vehicule_id:
            raise ErreurMetier(
                gettext(
                    "Le type choisi ne correspond pas au véhicule {immatriculation} "
                    "({type_vehicule})."
                ).format(
                    immatriculation=vehicule.immatriculation,
                    type_vehicule=vehicule.type_vehicule,
                ),
                champ='type_vehicule',
            )
        type_vehicule = vehicule.type_vehicule
    if type_vehicule is None:
        raise ErreurMetier(
            gettext("Choisissez le type de véhicule à laver."), champ='type_vehicule',
        )
    return regles_types.verifier_type_propose(type_vehicule)


def _montant(type_vehicule, abonnement, date_reservation):
    """PX2 et PX3 : (montant figé, lavage compris dans le forfait ?)."""
    if abonnement is None:
        return type_vehicule.prix, False
    if abonnement.type_vehicule_id != type_vehicule.pk:
        raise ErreurMetier(
            gettext(
                "Cet abonnement couvre les véhicules de type « {type_vehicule} » : choisissez un "
                "véhicule de ce type ou réservez sans l'abonnement."
            ).format(type_vehicule=abonnement.type_vehicule),
            champ='abonnement',
        )
    debut, fin = forfaits.periode_contenant(abonnement, date_reservation)
    if forfaits.lavages_compris_utilises(abonnement, debut, fin) < abonnement.lavages_par_mois:
        return forfaits.ZERO, True
    return type_vehicule.prix, False


def _confirmer_si_mois_paye(reservation, abonnement, date_reservation):
    """PX4, à la création."""
    debut, _ = forfaits.periode_contenant(abonnement, date_reservation)
    if forfaits.montant_paye_du_mois(abonnement, debut) > forfaits.ZERO:
        confirmer_reservation(reservation)


def creer_reservation(
    *, client, date_reservation, creneau, type_vehicule=None, vehicule=None, abonnement=None,
    lieu=None, point_eau_disponible=None, memoriser_lieu=True,
):
    """
    Crée une réservation « en attente » au montant figé (PX1 à PX3) ; un lavage compris dans
    un mois d'abonnement déjà payé est aussitôt confirmé (PX4). `lieu` : champs de lieu reçus
    (zone, repere, latitude, longitude), voir lieu_de_reservation.
    """
    _verifier_point_eau(client, point_eau_disponible)
    _verifier_date_et_vehicule(client, date_reservation, vehicule)
    lieu_retenu = lieu_de_reservation(client, lieu or {})

    with transaction.atomic():
        verrouiller_client(client.pk)
        if abonnement is not None:
            _verifier_abonnement(client, abonnement, date_reservation)
        type_vehicule = _type_retenu(type_vehicule, vehicule)
        montant, compris = _montant(type_vehicule, abonnement, date_reservation)
        deja_prise = Reservation.objects.filter(
            client=client, date_reservation=date_reservation, creneau=creneau,
        ).exclude(statut=StatutReservation.ANNULEE).exists()
        if deja_prise:
            raise ErreurMetier(MESSAGE_CRENEAU_PRIS, champ='creneau')
        try:
            # Savepoint : une collision rattrapée par la contrainte en base laisse la
            # transaction englobante utilisable.
            with transaction.atomic():
                reservation = Reservation.objects.create(
                    client=client,
                    date_reservation=date_reservation,
                    creneau=creneau,
                    statut=StatutReservation.EN_ATTENTE,
                    type_vehicule=type_vehicule,
                    montant=montant,
                    vehicule=vehicule,
                    abonnement=abonnement,
                    **lieu_retenu,
                )
        except IntegrityError:
            raise ErreurMetier(MESSAGE_CRENEAU_PRIS, champ='creneau')
        if memoriser_lieu:
            _memoriser_lieu(client, lieu_retenu, point_eau_disponible)
        if compris:
            _confirmer_si_mois_paye(reservation, abonnement, date_reservation)
        return reservation


def _relire_verrouillee(reservation):
    return Reservation.objects.select_for_update().get(pk=reservation.pk)


def annuler_reservation(reservation, *, acteur_est_admin=False):
    """RG4 : le Client jusqu'à la veille incluse ; l'Administrateur jusqu'à « terminée »."""
    with transaction.atomic():
        courante = _relire_verrouillee(reservation)
        if courante.statut == StatutReservation.ANNULEE:
            raise ErreurMetier(gettext("Cette réservation est déjà annulée."))
        if courante.statut == StatutReservation.TERMINEE:
            raise ErreurMetier(gettext("Une réservation terminée ne peut plus être annulée."))
        if not acteur_est_admin:
            derniere_date = courante.date_reservation - datetime.timedelta(
                days=DELAI_ANNULATION_CLIENT_JOURS
            )
            if timezone.localdate() > derniere_date:
                raise ErreurMetier(
                    gettext(
                        "L'annulation n'est possible que jusqu'à la veille de la réservation (au "
                        "plus tard le {derniere_date})."
                    ).format(derniere_date=_formater(derniere_date))
                )
        courante.statut = StatutReservation.ANNULEE
        courante.motif_annulation = (
            MotifAnnulation.ADMINISTRATEUR if acteur_est_admin else MotifAnnulation.CLIENT
        )
        courante.save(update_fields=['statut', 'motif_annulation'])
        if acteur_est_admin:
            # Le Client qui annule lui-même n'a pas besoin d'en être prévenu.
            notifications.reservation_annulee_par_administrateur(courante)
    reservation.statut = courante.statut
    reservation.motif_annulation = courante.motif_annulation
    return reservation


def confirmer_reservation(reservation):
    """
    en attente -> confirmée, au plus tard le jour de la réservation. Appelée par
    l'Administrateur, plus tard aussi par paiements.
    """
    with transaction.atomic():
        courante = _relire_verrouillee(reservation)
        if courante.statut != StatutReservation.EN_ATTENTE:
            raise ErreurMetier(
                gettext(
                    "Seule une réservation en attente peut être confirmée (statut actuel : "
                    "{statut})."
                ).format(statut=courante.get_statut_display().lower())
            )
        if timezone.localdate() > courante.date_reservation:
            raise ErreurMetier(
                gettext(
                    "Cette réservation ne peut plus être confirmée : sa date ({date}) est "
                    "dépassée."
                ).format(date=_formater(courante.date_reservation))
            )
        courante.statut = StatutReservation.CONFIRMEE
        courante.save(update_fields=['statut'])
        notifications.reservation_confirmee(courante)
    reservation.statut = StatutReservation.CONFIRMEE
    return reservation


def terminer_reservation(reservation):
    """confirmée -> terminée, au plus tôt le jour de la réservation."""
    with transaction.atomic():
        courante = _relire_verrouillee(reservation)
        if courante.statut != StatutReservation.CONFIRMEE:
            raise ErreurMetier(
                gettext(
                    "Seule une réservation confirmée peut être terminée (statut actuel : "
                    "{statut})."
                ).format(statut=courante.get_statut_display().lower())
            )
        if timezone.localdate() < courante.date_reservation:
            raise ErreurMetier(
                gettext(
                    "Cette réservation ne peut pas être terminée avant le jour prévu ({date})."
                ).format(date=_formater(courante.date_reservation))
            )
        courante.statut = StatutReservation.TERMINEE
        courante.save(update_fields=['statut'])
    reservation.statut = StatutReservation.TERMINEE
    return reservation


def reservations_echues():
    """
    Réservations à expirer : encore « en attente » alors que leur date est passée (on est
    au moins le lendemain). Cohérent avec confirmer_reservation, qui accepte jusqu'au jour
    de la réservation inclus : une réservation en attente est donc soit confirmable, soit
    à expirer, sans zone grise. Les réservations confirmées ne sont jamais concernées.
    """
    return Reservation.objects.filter(
        statut=StatutReservation.EN_ATTENTE, date_reservation__lt=timezone.localdate(),
    )


def expirer_reservations_echues():
    """
    Annule les réservations échues non traitées, avec le motif « expiration », prévient
    chaque client concerné et retourne leur nombre. Idempotente : relancée, elle ne trouve
    plus rien. Les réservations échues sont d'abord verrouillées (SELECT ... FOR UPDATE) :
    si un administrateur confirme une réservation au même instant, PostgreSQL réévalue la
    condition une fois son verrou levé et la laisse confirmée (ni annulée, ni notifiée).
    Destinée à être appelée par un planificateur (voir la commande `expirer_reservations`).
    """
    with transaction.atomic():
        echues = list(reservations_echues().select_for_update().order_by('pk'))
        if not echues:
            return 0
        nombre = Reservation.objects.filter(pk__in=[r.pk for r in echues]).update(
            statut=StatutReservation.ANNULEE, motif_annulation=MotifAnnulation.EXPIRATION,
        )
        notifications.reservations_expirees(echues)
    return nombre


def reservations_apres_fin_abonnement(abonnement, nouvelle_fin):
    """Réservations non annulées de l'abonnement dont la date dépasse la nouvelle fin (A3)."""
    return list(
        Reservation.objects.filter(abonnement=abonnement, date_reservation__gt=nouvelle_fin)
        .exclude(statut=StatutReservation.ANNULEE)
        .order_by('date_reservation', 'creneau', 'id_reservation')
    )