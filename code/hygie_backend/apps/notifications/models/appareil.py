from django.conf import settings
from django.db import models
from django.utils import timezone

LONGUEUR_MAX_JETON = 512


class Plateforme(models.TextChoices):
    ANDROID = 'android', 'Android'
    IOS = 'ios', 'iPhone (iOS)'
    WEB = 'web', 'Navigateur web'


class AppareilNotification(models.Model):
    """
    Appareil qui reçoit les notifications push d'un utilisateur : jeton d'enregistrement
    Firebase Cloud Messaging (FCM) remis par l'application mobile. Un jeton n'appartient
    qu'à un compte à la fois (unique) ; `vu_le` est mis à jour à chaque enregistrement.
    """
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='appareils_notification',
    )
    jeton = models.CharField(max_length=LONGUEUR_MAX_JETON, unique=True)
    plateforme = models.CharField(max_length=10, choices=Plateforme.choices)
    cree_le = models.DateTimeField(default=timezone.now, editable=False)
    vu_le = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'appareil_notification'
        verbose_name = 'Appareil (notifications push)'
        verbose_name_plural = 'Appareils (notifications push)'

    def __str__(self):
        return f'{self.get_plateforme_display()} de {self.utilisateur_id}'
