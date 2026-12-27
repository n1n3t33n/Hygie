from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    """
    Notifications dans l'application (liste lu / non lu) et envoi push par Firebase Cloud
    Messaging (décision validée du 24/12/2026 : « Liste + push FCM »).

    Dépendance : cette app ne dépend QUE de comptes. Ce sont les services métier
    (reservations, missions, evaluations) qui appellent services/notifications.notifier.
    """
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.notifications'
    label = 'notifications'
