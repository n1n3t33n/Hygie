"""
Forfait mensuel d'un abonnement (décision du 26/12/2026) : mois d'abonnement, quota de lavages
compris et paiement du mois. Module sans dépendance vers les autres services, utilisé par
services/reservations.py, services/abonnements.py et l'app paiements.

  M1 — les mois d'abonnement se comptent à partir de date_debut : un abonnement commencé le
       15 mars a des mois du 15 mars au 14 avril, du 15 avril au 14 mai, etc. Un début le 31
       donne un mois qui commence le dernier jour des mois plus courts (28 ou 29 février,
       30 avril…). Le dernier mois s'arrête à date_fin si elle est renseignée ;
  M2 — un lavage compris dans le forfait a un montant de 0. Le quota d'un mois compte les
       réservations non annulées de l'abonnement, à une date de ce mois, avec un montant de 0 :
       annuler un lavage compris libère sa place ;
  M3 — un mois est « payé » dès qu'il a reçu un paiement, même partiel ; le total payé pour un
       mois ne dépasse jamais le prix mensuel figé sur l'abonnement.
"""
import calendar
import datetime
from decimal import Decimal

from django.db.models import Sum
from django.utils.translation import gettext

from apps.reservations.models import StatutReservation

from .exceptions import ErreurMetier

ZERO = Decimal('0')


def _formater(date):
    return date.strftime('%d/%m/%Y')


def ajouter_mois(jour, nombre):
    """Même jour `nombre` mois plus tard, ramené au dernier jour d'un mois plus court."""
    annees, mois = divmod(jour.month - 1 + nombre, 12)
    annee, mois = jour.year + annees, mois + 1
    return datetime.date(annee, mois, min(jour.day, calendar.monthrange(annee, mois)[1]))


def decrire_periode(debut, fin):
    """« du 01/01/2027 au 31/03/2027 » ou « à partir du 01/01/2027 » (fin facultative)."""
    if fin is None:
        return gettext("à partir du {debut}").format(debut=_formater(debut))
    return gettext("du {debut} au {fin}").format(debut=_formater(debut), fin=_formater(fin))


def periode_contenant(abonnement, jour, *, champ='date_reservation'):
    """M1 : (premier jour, dernier jour) du mois d'abonnement qui contient `jour`."""
    debut_abonnement, fin_abonnement = abonnement.date_debut, abonnement.date_fin
    if jour < debut_abonnement or (fin_abonnement is not None and jour > fin_abonnement):
        periode = decrire_periode(debut_abonnement, fin_abonnement)
        raise ErreurMetier(
            gettext(
                "La date du {jour} est hors de la période de cet abonnement ({periode})."
            ).format(jour=_formater(jour), periode=periode),
            champ=champ,
        )
    rang = (jour.year - debut_abonnement.year) * 12 + jour.month - debut_abonnement.month
    if ajouter_mois(debut_abonnement, rang) > jour:
        rang -= 1
    debut = ajouter_mois(debut_abonnement, rang)
    fin = ajouter_mois(debut_abonnement, rang + 1) - datetime.timedelta(days=1)
    if fin_abonnement is not None:
        fin = min(fin, fin_abonnement)
    return debut, fin


def lavages_compris_utilises(abonnement, debut, fin):
    """M2."""
    return (
        abonnement.reservations.filter(date_reservation__range=(debut, fin), montant=ZERO)
        .exclude(statut=StatutReservation.ANNULEE)
        .count()
    )


def montant_paye_du_mois(abonnement, debut):
    """M3 : somme des paiements du mois qui commence à `debut`."""
    total = abonnement.paiements_mensuels.filter(debut_periode=debut).aggregate(
        total=Sum('montant'),
    )['total']
    return total or ZERO


def etat_du_mois(abonnement, jour):
    """Situation du mois d'abonnement qui contient `jour`, pour l'application et l'admin."""
    debut, fin = periode_contenant(abonnement, jour, champ='date')
    utilises = lavages_compris_utilises(abonnement, debut, fin)
    paye = montant_paye_du_mois(abonnement, debut)
    return {
        'debut': debut,
        'fin': fin,
        'lavages_compris': abonnement.lavages_par_mois,
        'lavages_utilises': utilises,
        'lavages_restants': max(abonnement.lavages_par_mois - utilises, 0),
        'prix_mensuel': abonnement.prix_mensuel,
        'montant_paye': paye,
        'reste_a_payer': max(abonnement.prix_mensuel - paye, ZERO),
        'paye': paye > ZERO,
    }
