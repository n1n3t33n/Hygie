from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as ErreurValidationDjango

from apps.comptes.services import sessions as service_sessions
from apps.comptes.services.exceptions import ErreurMetier


def verifier_ancien_mot_de_passe(utilisateur, ancien):
    """L'ancien mot de passe doit être exact."""
    if not utilisateur.check_password(ancien):
        raise ErreurMetier("Ancien mot de passe incorrect.", champ='ancien_mot_de_passe')


def verifier_nouveau_mot_de_passe(utilisateur, ancien, nouveau):
    """Le nouveau mot de passe doit différer de l'ancien et respecter la politique Django."""
    if nouveau == ancien:
        raise ErreurMetier(
            "Le nouveau mot de passe doit être différent de l'ancien.",
            champ='nouveau_mot_de_passe',
        )
    try:
        validate_password(nouveau, utilisateur)
    except ErreurValidationDjango as erreur:
        raise ErreurMetier(' '.join(erreur.messages), champ='nouveau_mot_de_passe')


def changer_mot_de_passe(utilisateur, ancien, nouveau):
    """Applique les règles puis enregistre le nouveau mot de passe."""
    verifier_ancien_mot_de_passe(utilisateur, ancien)
    verifier_nouveau_mot_de_passe(utilisateur, ancien, nouveau)
    utilisateur.set_password(nouveau)
    utilisateur.save(update_fields=['password'])
    # Ferme les sessions ouvertes sur les autres appareils.
    service_sessions.revoquer_jetons(utilisateur)
