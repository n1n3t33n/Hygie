"""
Statistiques de pilotage pour l'Administrateur (processus P7, Réf. 67).

Décision provisoire du 22/12/2026 (liste à valider, facile à compléter) : sur une période
[du ; au] en jours locaux (Africa/Abidjan), 366 jours au plus, par défaut le mois en cours :
  - réservations  : par date de réservation, total, répartition par statut et motifs
                    d'annulation ;
  - paiements     : par date de paiement, nombre, montant total et répartition par mode ;
                    remboursements (enregistrés hors application, décision du 22/12/2026) comptés
                    selon leur date de remboursement : montant_rembourse et montant_net
                    (= montant_total - montant_rembourse, négatif si le remboursé dépasse l'encaissé
                    de la période) ;
  - paiements_abonnements : forfaits mensuels encaissés (décision du 26/12/2026), par date de
                    paiement, nombre, montant total et répartition par mode ;
  - missions      : nombre de missions terminées dans la période ;
  - avis          : avis des missions terminées dans la période, nombre et note moyenne
                    (un avis n'a pas de date propre) ; les avis masqués par la modération
                    (décision du 22/12/2026) sont exclus du nombre et de la moyenne et
                    comptés à part dans `masques` ;
  - signalements  : signalements des missions démarrées dans la période, par type
                    (un signalement n'a pas de date propre) ;
  - clients       : nouveaux comptes Client créés dans la période.
Lecture seule : aucune donnée n'est modifiée.
"""
import datetime
from decimal import Decimal

from django.db.models import Avg, Count, Sum
from django.utils import timezone
from django.utils.translation import gettext

from apps.comptes.models import Client
from apps.evaluations.models import Avis, Signalement, TypeSignalement
from apps.missions.models import Mission
from apps.paiements.models import Paiement, PaiementAbonnement, Remboursement
from apps.paiements.models import MoyenPaiement
from apps.reservations.models import Reservation, StatutReservation
from apps.reservations.models.reservation import MotifAnnulation
from apps.reservations.services.exceptions import ErreurMetier

PERIODE_MAX_JOURS = 366
DECIMALES_NOTE = 2


def periode_par_defaut():
    """Du premier jour du mois en cours à aujourd'hui (jour local)."""
    aujourd_hui = timezone.localdate()
    return aujourd_hui.replace(day=1), aujourd_hui


def verifier_periode(du, au):
    """Période ordonnée et limitée à PERIODE_MAX_JOURS jours."""
    if du > au:
        raise ErreurMetier(
            gettext("La date de fin doit être postérieure ou égale à la date de début."),
            champ='au',
        )
    if (au - du).days + 1 > PERIODE_MAX_JOURS:
        raise ErreurMetier(
            gettext("La période ne peut pas dépasser {maximum} jours.").format(
                maximum=PERIODE_MAX_JOURS,
            ),
            champ='au',
        )


def _bornes(du, au):
    """Instants [début du jour `du` ; début du lendemain de `au`[ dans le fuseau local."""
    fuseau = timezone.get_current_timezone()
    debut = datetime.datetime.combine(du, datetime.time.min, tzinfo=fuseau)
    fin = datetime.datetime.combine(au + datetime.timedelta(days=1), datetime.time.min, tzinfo=fuseau)
    return debut, fin


def _repartition(queryset, champ, choix):
    """Compte par valeur de `champ`, avec 0 pour chaque valeur possible absente."""
    # order_by() vide : un tri par défaut du modèle fausserait le regroupement.
    comptes = dict(queryset.order_by().values(champ).annotate(n=Count('pk')).values_list(champ, 'n'))
    return {valeur: comptes.get(valeur, 0) for valeur in choix.values}


def _reservations(du, au):
    reservations = Reservation.objects.filter(date_reservation__range=(du, au))
    return {
        'total': reservations.count(),
        'par_statut': _repartition(reservations, 'statut', StatutReservation),
        'annulees_par_motif': _repartition(
            reservations.filter(statut=StatutReservation.ANNULEE), 'motif_annulation', MotifAnnulation,
        ),
    }


def _encaissements(modele, debut, fin):
    """Nombre, total et répartition par mode des paiements d'un modèle sur la période."""
    paiements = modele.objects.filter(date_paiement__gte=debut, date_paiement__lt=fin)
    par_mode = {
        ligne['mode_paiement']: ligne
        for ligne in paiements.order_by().values('mode_paiement').annotate(
            nombre=Count('pk'), montant=Sum('montant'),
        )
    }
    total = paiements.aggregate(montant=Sum('montant'))['montant'] or Decimal('0')
    return paiements.count(), total, {
        mode: {
            'nombre': par_mode.get(mode, {}).get('nombre', 0),
            'montant': f"{par_mode.get(mode, {}).get('montant') or 0:.2f}",
        }
        for mode in MoyenPaiement.objects.order_by('ordre', 'nom').values_list('code', flat=True)
    }


def _paiements_abonnements(debut, fin):
    nombre, total, par_mode = _encaissements(PaiementAbonnement, debut, fin)
    return {'nombre': nombre, 'montant_total': f'{total:.2f}', 'par_mode': par_mode}


def _paiements(debut, fin):
    nombre, total, par_mode = _encaissements(Paiement, debut, fin)
    rembourse = Remboursement.objects.filter(
        date_remboursement__gte=debut, date_remboursement__lt=fin,
    ).aggregate(montant=Sum('montant'))['montant'] or Decimal('0')
    return {
        'nombre': nombre,
        'montant_total': f'{total:.2f}',
        'montant_rembourse': f'{rembourse:.2f}',
        'montant_net': f'{total - rembourse:.2f}',
        'par_mode': par_mode,
    }


def _avis(debut, fin):
    avis = Avis.objects.filter(mission__terminee_le__gte=debut, mission__terminee_le__lt=fin)
    resultat = avis.filter(masque=False).aggregate(nombre=Count('pk'), moyenne=Avg('note'))
    moyenne = resultat['moyenne']
    return {
        'nombre': resultat['nombre'],
        'masques': avis.filter(masque=True).count(),
        'note_moyenne': round(float(moyenne), DECIMALES_NOTE) if moyenne is not None else None,
    }


def _signalements(debut, fin):
    signalements = Signalement.objects.filter(
        mission__demarree_le__gte=debut, mission__demarree_le__lt=fin,
    )
    return {
        'total': signalements.count(),
        'par_type': _repartition(signalements, 'type_signalement', TypeSignalement),
    }


def statistiques(du, au):
    """Tableau de bord de la période (voir la docstring du module)."""
    verifier_periode(du, au)
    debut, fin = _bornes(du, au)
    return {
        'periode': {'du': du.isoformat(), 'au': au.isoformat()},
        'reservations': _reservations(du, au),
        'paiements': _paiements(debut, fin),
        'paiements_abonnements': _paiements_abonnements(debut, fin),
        'missions': {
            'terminees': Mission.objects.filter(terminee_le__gte=debut, terminee_le__lt=fin).count(),
        },
        'avis': _avis(debut, fin),
        'signalements': _signalements(debut, fin),
        'clients': {
            'nouveaux': Client.objects.filter(
                utilisateur__date_joined__gte=debut, utilisateur__date_joined__lt=fin,
            ).count(),
        },
    }
