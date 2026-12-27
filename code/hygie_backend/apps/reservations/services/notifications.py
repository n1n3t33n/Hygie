"""
Notifications envoyées au Client par les réservations (décision du 24/12/2026 : « Liste +
push FCM »). Appelées par services/reservations.py dans la transaction de l'action ; textes
courts, sans donnée sensible. `donnees.reservation_id` permet au mobile d'ouvrir la réservation.

Le Client a pour clé primaire son Utilisateur : reservation.client_id est donc l'identifiant
du destinataire, sans requête supplémentaire.
"""
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy

from apps.notifications.models import TypeNotification
from apps.notifications.services.notifications import notifier
from apps.reservations.models import Creneau

# Textes « paresseux » (gettext_lazy, format_lazy) : notifier() les rédige dans la langue de
# chaque destinataire (comptes/services/langues.py, L2), pas dans celle de la requête.


def libelle_creneau(reservation):
    """Libellé traduisible du créneau (get_creneau_display le figerait dans la langue active)."""
    return Creneau(reservation.creneau).label


def decrire_creneau(reservation):
    """« du 25/12/2026 – Matin (4h–6h30) » : la date et le créneau du lavage."""
    return format_lazy(
        gettext_lazy("du {date} – {creneau}"),
        date=reservation.date_reservation.strftime('%d/%m/%Y'),
        creneau=libelle_creneau(reservation),
    )


def _notifier_client(reservation, type_notification, titre, message):
    notifier(
        [reservation.client_id], type_notification, titre, message,
        {'reservation_id': reservation.pk},
    )


def reservation_confirmee(reservation):
    _notifier_client(
        reservation, TypeNotification.RESERVATION_CONFIRMEE, gettext_lazy("Réservation confirmée"),
        format_lazy(
            gettext_lazy("Votre lavage {quand} est confirmé. Merci de votre confiance !"),
            quand=decrire_creneau(reservation),
        ),
    )


def reservation_annulee_par_administrateur(reservation):
    _notifier_client(
        reservation, TypeNotification.RESERVATION_ANNULEE, gettext_lazy("Réservation annulée"),
        format_lazy(
            gettext_lazy(
                "Votre réservation {quand} a été annulée par notre équipe. Contactez-nous pour "
                "toute question."
            ),
            quand=decrire_creneau(reservation),
        ),
    )


def rappels_veille(reservations):
    """Rappel la veille du lavage (services/rappels.py) : une notification par réservation."""
    for reservation in reservations:
        _notifier_client(
            reservation, TypeNotification.RAPPEL_VEILLE, gettext_lazy("Rappel : lavage demain"),
            format_lazy(
                gettext_lazy(
                    "Votre lavage est prévu demain, {creneau}. Pensez à rendre le véhicule "
                    "accessible et le point d'eau disponible."
                ),
                creneau=libelle_creneau(reservation),
            ),
        )


def reservations_expirees(reservations):
    """Une notification par réservation expirée (chacune a sa date et son créneau)."""
    for reservation in reservations:
        _notifier_client(
            reservation, TypeNotification.RESERVATION_EXPIREE, gettext_lazy("Réservation expirée"),
            format_lazy(
                gettext_lazy(
                    "Votre réservation {quand} n'a pas été confirmée à temps : elle a été "
                    "annulée. Vous pouvez réserver un nouveau créneau."
                ),
                quand=decrire_creneau(reservation),
            ),
        )
