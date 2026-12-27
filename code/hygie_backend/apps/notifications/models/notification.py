from django.conf import settings
from django.db import models
from django.utils import timezone

LONGUEUR_MAX_TITRE = 120


class TypeNotification(models.TextChoices):
    """
    Événements notifiés (décision du 24/12/2026). Le mobile s'appuie sur ce type et sur
    `donnees` pour ouvrir le bon écran (voir docs/contrat-api-mobile.md).
    """
    RESERVATION_CONFIRMEE = 'reservation_confirmee', 'Réservation confirmée'
    RESERVATION_ANNULEE = 'reservation_annulee', 'Réservation annulée'
    RESERVATION_EXPIREE = 'reservation_expiree', 'Réservation expirée'
    RAPPEL_VEILLE = 'rappel_veille', 'Rappel : lavage demain'
    MISSION_PLANIFIEE = 'mission_planifiee', 'Lavage planifié'
    MISSION_AGENTS_MODIFIES = 'mission_agents_modifies', 'Équipe du lavage modifiée'
    MISSION_AFFECTEE = 'mission_affectee', 'Nouvelle mission affectée'
    MISSION_DEMARREE = 'mission_demarree', 'Lavage démarré'
    MISSION_TERMINEE = 'mission_terminee', 'Lavage terminé'
    SIGNALEMENT_CREE = 'signalement_cree', 'Nouveau signalement'


class Notification(models.Model):
    """
    Notification affichée dans l'application d'un utilisateur. Non lue tant que `lue_le`
    est vide. `donnees` ne contient que des identifiants utiles à la navigation
    (reservation_id, mission_id, signalement_id...), jamais de donnée sensible.
    """
    destinataire = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications',
    )
    type = models.CharField(max_length=40, choices=TypeNotification.choices)
    titre = models.CharField(max_length=LONGUEUR_MAX_TITRE)
    message = models.TextField()
    donnees = models.JSONField(default=dict, blank=True)
    cree_le = models.DateTimeField(default=timezone.now, editable=False)
    lue_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'notification'
        verbose_name = 'Notification'
        verbose_name_plural = 'Notifications'
        indexes = [
            models.Index(
                fields=['destinataire', 'lue_le', '-cree_le'],
                name='notif_dest_lue_cree_idx',
            ),
        ]

    @property
    def lue(self):
        return self.lue_le is not None

    def __str__(self):
        return f'{self.get_type_display()} pour {self.destinataire_id} ({self.cree_le:%d/%m/%Y %H:%M})'
