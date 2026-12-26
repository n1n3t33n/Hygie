"""
Rappel la veille du lavage (décision du 25/12/2026 : « rappel la veille à ajouter avant la
version stable »).

  RP1 — la veille de sa date, une réservation confirmée vaut au Client une notification de
        rappel (liste et push, voir services/notifications.py) ;
  RP2 — un seul rappel par réservation : rappel_envoye_le est renseigné dans la même
        transaction que la notification ; relancer la commande ne renvoie rien ;
  RP3 — les réservations en attente, annulées ou terminées n'ont pas de rappel. Une
        réservation confirmée après le passage de la commande reçoit le sien au passage
        suivant, s'il a encore lieu la veille : la commande peut donc tourner plusieurs fois
        dans la journée (voir la commande `envoyer_rappels_veille`).
"""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.reservations.models import Reservation, StatutReservation

from . import notifications


def reservations_a_rappeler():
    """RP1, RP3 : confirmées, prévues demain (heure d'Abidjan), sans rappel envoyé."""
    return Reservation.objects.filter(
        statut=StatutReservation.CONFIRMEE,
        date_reservation=timezone.localdate() + timedelta(days=1),
        rappel_envoye_le__isnull=True,
    )


def envoyer_rappels_veille():
    """
    RP1, RP2 : prévient chaque client concerné et retourne le nombre de rappels envoyés.
    Les réservations sont verrouillées (SELECT ... FOR UPDATE) : deux passages simultanés ou
    une annulation au même instant ne produisent ni doublon ni rappel pour une réservation
    annulée (PostgreSQL réévalue la condition une fois le verrou levé).
    """
    with transaction.atomic():
        a_rappeler = list(reservations_a_rappeler().select_for_update().order_by('pk'))
        if not a_rappeler:
            return 0
        Reservation.objects.filter(pk__in=[r.pk for r in a_rappeler]).update(
            rappel_envoye_le=timezone.now(),
        )
        notifications.rappels_veille(a_rappeler)
    return len(a_rappeler)
