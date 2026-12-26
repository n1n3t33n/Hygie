"""
Notifications envoyées au Client par les réservations (décision du 24/12/2026 : « Liste +
push FCM »). Appelées par services/reservations.py dans la transaction de l'action ; textes
courts, sans donnée sensible. `donnees.reservation_id` permet au mobile d'ouvrir la réservation.

Le Client a pour clé primaire son Utilisateur : reservation.client_id est donc l'identifiant
du destinataire, sans requête supplémentaire.
"""
from apps.notifications.models import TypeNotification
from apps.notifications.services.notifications import notifier


def decrire_creneau(reservation):
    """« du 25/12/2026 – Matin (4h–6h30) » : la date et le créneau du lavage."""
    return (
        f"du {reservation.date_reservation.strftime('%d/%m/%Y')} "
        f"– {reservation.get_creneau_display()}"
    )


def _notifier_client(reservation, type_notification, titre, message):
    notifier(
        [reservation.client_id], type_notification, titre, message,
        {'reservation_id': reservation.pk},
    )


def reservation_confirmee(reservation):
    _notifier_client(
        reservation, TypeNotification.RESERVATION_CONFIRMEE, "Réservation confirmée",
        f"Votre lavage {decrire_creneau(reservation)} est confirmé. Merci de votre confiance !",
    )


def reservation_annulee_par_administrateur(reservation):
    _notifier_client(
        reservation, TypeNotification.RESERVATION_ANNULEE, "Réservation annulée",
        f"Votre réservation {decrire_creneau(reservation)} a été annulée par notre équipe. "
        "Contactez-nous pour toute question.",
    )


def rappels_veille(reservations):
    """Rappel la veille du lavage (services/rappels.py) : une notification par réservation."""
    for reservation in reservations:
        _notifier_client(
            reservation, TypeNotification.RAPPEL_VEILLE, "Rappel : lavage demain",
            f"Votre lavage est prévu demain, {reservation.get_creneau_display()}. "
            "Pensez à rendre le véhicule accessible et le point d'eau disponible.",
        )


def reservations_expirees(reservations):
    """Une notification par réservation expirée (chacune a sa date et son créneau)."""
    for reservation in reservations:
        _notifier_client(
            reservation, TypeNotification.RESERVATION_EXPIREE, "Réservation expirée",
            f"Votre réservation {decrire_creneau(reservation)} n'a pas été confirmée à temps : "
            "elle a été annulée. Vous pouvez réserver un nouveau créneau.",
        )
