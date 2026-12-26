import secrets
import string

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as ErreurValidationDjango
from django.db import transaction
from django.utils.translation import gettext

from apps.comptes.services import sessions as service_sessions
from apps.comptes.services.exceptions import ErreurMetier

LONGUEUR_MOT_DE_PASSE_TEMPORAIRE = 12
MAX_ESSAIS_GENERATION = 20
SYMBOLES_TEMPORAIRES = '#@$%*+-='
# Sans caractères ambigus (0/O, 1/l/I) : l'administrateur le dicte souvent par téléphone.
LETTRES_MINUSCULES = 'abcdefghjkmnpqrstuvwxyz'
LETTRES_MAJUSCULES = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
CHIFFRES = '23456789'


def verifier_ancien_mot_de_passe(utilisateur, ancien):
    """L'ancien mot de passe doit être exact."""
    if not utilisateur.check_password(ancien):
        raise ErreurMetier(gettext("Ancien mot de passe incorrect."), champ='ancien_mot_de_passe')


def verifier_nouveau_mot_de_passe(utilisateur, ancien, nouveau):
    """Le nouveau mot de passe doit différer de l'ancien et respecter la politique Django."""
    if nouveau == ancien:
        raise ErreurMetier(
            gettext("Le nouveau mot de passe doit être différent de l'ancien."),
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


def _tirer_mot_de_passe_temporaire():
    """Un caractère de chaque famille, complété au hasard, puis mélangé (tirage sûr)."""
    familles = [LETTRES_MINUSCULES, LETTRES_MAJUSCULES, CHIFFRES, SYMBOLES_TEMPORAIRES]
    tous = ''.join(familles)
    caracteres = [secrets.choice(famille) for famille in familles]
    caracteres += [secrets.choice(tous) for _ in range(LONGUEUR_MOT_DE_PASSE_TEMPORAIRE - len(familles))]
    secrets.SystemRandom().shuffle(caracteres)
    return ''.join(caracteres)


def generer_mot_de_passe_temporaire(utilisateur):
    """Mot de passe temporaire robuste, accepté par la politique Django pour ce compte."""
    for _ in range(MAX_ESSAIS_GENERATION):
        candidat = _tirer_mot_de_passe_temporaire()
        try:
            validate_password(candidat, utilisateur)
        except ErreurValidationDjango:
            continue
        return candidat
    raise ErreurMetier(gettext("Impossible de générer un mot de passe temporaire valide."))


def reinitialiser_par_administrateur(administrateur, utilisateur_cible):
    """
    Réinitialisation par l'administrateur (décision validée du 22/12/2026) : génère un
    mot de passe temporaire, ferme toutes les sessions du compte et le renvoie en clair
    UNE SEULE FOIS (il n'est stocké nulle part). Un compte inactif est autorisé : l'admin
    peut ainsi préparer une réactivation. Un administrateur ne peut pas viser son propre
    compte : il passe par le changement de mot de passe normal.
    """
    if administrateur.pk == utilisateur_cible.pk:
        raise ErreurMetier(
            gettext(
                "Vous ne pouvez pas réinitialiser votre propre mot de passe ici : utilisez le "
                "changement de mot de passe."
            )
        )
    temporaire = generer_mot_de_passe_temporaire(utilisateur_cible)
    with transaction.atomic():
        utilisateur_cible.set_password(temporaire)
        utilisateur_cible.save(update_fields=['password'])
        service_sessions.revoquer_jetons(utilisateur_cible)
    return temporaire
