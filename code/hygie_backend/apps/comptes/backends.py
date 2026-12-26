from django.contrib.auth.backends import ModelBackend

from apps.comptes.models.utilisateur import Utilisateur
from apps.comptes.services import connexion as service_connexion


class IdentifiantBackend(ModelBackend):
    """
    Connexion par téléphone, e-mail ou nom d'utilisateur (décision du 26/12/2026, règles C1
    et C2 de services/connexion.py). Sert à l'API (`identifiant` du jeton JWT) et à la page
    de connexion du back-office (`username`). Les permissions restent celles de ModelBackend.
    Applique aussi la règle C4 (blocage après plusieurs mots de passe faux).
    """

    def authenticate(self, request, username=None, password=None, identifiant=None, **kwargs):
        valeur = identifiant if identifiant is not None else username
        if valeur is None or password is None:
            return None
        utilisateur = (
            None if service_connexion.connexion_bloquee(valeur)
            else service_connexion.trouver_utilisateur(valeur)
        )
        if utilisateur is None:
            # Même coût qu'un vrai essai : la durée ne révèle ni le compte ni le blocage.
            Utilisateur().set_password(password)
        elif utilisateur.check_password(password) and self.user_can_authenticate(utilisateur):
            service_connexion.effacer_echecs(valeur)
            return utilisateur
        service_connexion.noter_echec(valeur)
        return None
