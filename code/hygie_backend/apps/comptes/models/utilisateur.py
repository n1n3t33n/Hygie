from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower

from .agent import Role as AgentRole


class Langue(models.TextChoices):
    """Langues proposées (Réf. 77) ; mêmes codes que settings.LANGUAGES."""
    FRANCAIS = 'fr', 'Français'
    ANGLAIS = 'en', 'English'


class Utilisateur(AbstractUser):
    """
    Modèle d'authentification unique (AUTH_USER_MODEL).
    Porte uniquement la connexion et les permissions Django (is_staff, is_superuser).

    Rôle métier déterminé par le profil OneToOne rattaché :
      - Client         -> utilisateur.client
      - Agent          -> utilisateur.agent (voir Agent.role : agent_laveur / chef_equipe)
      - Administrateur -> utilisateur.administrateur

    Un Utilisateur ne doit porter qu'un seul de ces trois profils à la fois.
    Cette exclusivité n'est pas garantie au niveau base de données (OneToOne inversé
    ne le permet pas nativement) — à appliquer au niveau des serializers de
    création de compte (étape à venir, par app).

    Le rôle métier ("client" / "agent" / "chef_equipe" / "administrateur") est
    calculé dynamiquement via get_role() et exposé comme claim JWT "role"
    (voir UtilisateurTokenObtainPairSerializer).

    telephone : porté par le compte, pas par le profil (décision du 26/12/2026) : un numéro
    n'appartient qu'à un seul compte, tous rôles confondus, et sert d'identifiant de
    connexion. Format et règles : services/telephones.py ; vide = pas de numéro.
    """
    telephone = models.CharField(
        max_length=20, blank=True, default='',
        help_text="Numéro au format +225 suivi des 10 chiffres ; sert aussi à se connecter.",
    )
    # Langue des notifications et des push de ce compte (services/langues.py, L2).
    langue = models.CharField(max_length=2, choices=Langue.choices, default=Langue.FRANCAIS)

    class Meta:
        db_table = 'utilisateur'
        verbose_name = 'Utilisateur'
        verbose_name_plural = 'Utilisateurs'
        constraints = [
            # Décision du 22/12/2026 : une adresse e-mail renseignée n'appartient qu'à un
            # compte, sans tenir compte des majuscules ; l'e-mail reste facultatif (vide
            # autorisé pour plusieurs comptes). Contrôle avec message clair :
            # services/emails.py.
            models.UniqueConstraint(
                Lower('email'),
                condition=~models.Q(email=''),
                name='utilisateur_email_unique_insensible_casse',
            ),
            # Décision du 26/12/2026 : un numéro renseigné n'appartient qu'à un compte.
            models.UniqueConstraint(
                fields=['telephone'],
                condition=~models.Q(telephone=''),
                name='utilisateur_telephone_unique',
            ),
            # Format international générique (+ et 8 à 15 chiffres) : les règles ivoiriennes
            # de la v1 sont dans services/telephones.py, la v2 n'aura pas à migrer.
            models.CheckConstraint(
                condition=models.Q(telephone='') | models.Q(telephone__regex=r'^\+[0-9]{8,15}$'),
                name='utilisateur_telephone_format',
            ),
        ]

    def get_role(self):
        """
        Calcule le rôle métier à partir du profil rattaché.
        Retourne 'administrateur', 'chef_equipe', 'agent', 'client',
        ou None si aucun profil n'est encore rattaché (cas transitoire : compte
        superutilisateur créé via createsuperuser, avant création manuelle
        du profil Administrateur correspondant — voir remarque plus bas).
        Ordre de priorité (administrateur > agent > client) : garde-fou en cas
        de données incohérentes, ne remplace pas la validation à l'inscription.
        """
        if hasattr(self, 'administrateur'):
            return 'administrateur'
        if hasattr(self, 'agent'):
            return 'chef_equipe' if self.agent.role == AgentRole.CHEF_EQUIPE else 'agent'
        if hasattr(self, 'client'):
            return 'client'
        return None

    def __str__(self):
        return self.get_full_name() or self.username