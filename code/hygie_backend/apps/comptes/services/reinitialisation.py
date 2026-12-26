"""
Mot de passe oublié par e-mail (décision validée du 22/12/2026 : e-mail d'abord, et par
l'administrateur ; SMS plus tard).

Le client demande un code à 6 chiffres, reçu par e-mail, valable 15 minutes, puis le
renvoie avec son nouveau mot de passe. Garde-fous :
  - aucune énumération des comptes : la demande répond toujours pareil, et la confirmation
    n'a qu'un seul message d'échec (adresse inconnue, code faux, expiré, utilisé, épuisé) ;
  - le code n'est stocké que haché ; 5 essais au plus par code ; 3 codes au plus par compte
    et par heure ; une nouvelle demande invalide les codes précédents ;
  - un compte désactivé ne reçoit rien ;
  - réinitialiser ferme toutes les sessions du compte (comme le changement de mot de passe).
"""
import secrets
from datetime import timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as ErreurValidationDjango
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy

from apps.comptes.models.code_reinitialisation import CodeReinitialisation
from apps.comptes.models.utilisateur import Utilisateur
from apps.comptes.services import emails as service_emails
from apps.comptes.services import sessions as service_sessions
from apps.comptes.services.exceptions import ErreurMetier

DUREE_VALIDITE_CODE = timedelta(minutes=15)
MAX_TENTATIVES = 5
MAX_DEMANDES_PAR_HEURE = 3
FENETRE_DEMANDES = timedelta(hours=1)
NOMBRE_CHIFFRES = 6

MESSAGE_DEMANDE = (
    gettext_lazy(
        "Si un compte actif correspond à cette adresse, un code de réinitialisation vient de lui "
        "être envoyé."
    )
)
MESSAGE_CODE_INVALIDE = gettext_lazy("Code invalide ou expiré.")


def generer_code():
    """Code à 6 chiffres tiré de façon sûre ; les zéros initiaux sont conservés."""
    return str(secrets.randbelow(10 ** NOMBRE_CHIFFRES)).zfill(NOMBRE_CHIFFRES)


def _compte_actif_par_email(email):
    adresse = service_emails.normaliser_email(email)
    if not adresse:
        return None
    return Utilisateur.objects.filter(email__iexact=adresse, is_active=True).first()


def _creer_code(utilisateur, maintenant):
    """
    Crée un code pour le compte, sous verrou du compte, et le renvoie en clair ; renvoie None
    si le plafond horaire est atteint. Invalide les codes encore valides.
    """
    with transaction.atomic():
        Utilisateur.objects.select_for_update().get(pk=utilisateur.pk)
        recents = CodeReinitialisation.objects.filter(
            utilisateur=utilisateur, cree_le__gte=maintenant - FENETRE_DEMANDES,
        ).count()
        if recents >= MAX_DEMANDES_PAR_HEURE:
            return None
        CodeReinitialisation.objects.filter(
            utilisateur=utilisateur, utilise_le__isnull=True, expire_le__gt=maintenant,
        ).update(expire_le=maintenant)
        code = generer_code()
        CodeReinitialisation.objects.create(
            utilisateur=utilisateur, code_hache=make_password(code),
            expire_le=maintenant + DUREE_VALIDITE_CODE,
        )
    return code


def demander_code(email):
    """
    Envoie un code par e-mail si un compte actif porte cette adresse (insensible à la casse)
    et si le plafond horaire n'est pas atteint. Ne signale jamais si l'adresse existe.
    """
    utilisateur = _compte_actif_par_email(email)
    if utilisateur is None:
        return
    code = _creer_code(utilisateur, timezone.now())
    if code is not None:
        service_emails.envoyer_code_reinitialisation(utilisateur, code, DUREE_VALIDITE_CODE)


def _verifier_code(utilisateur, code, maintenant):
    """
    Vérifie le dernier code valide sous verrou de ligne. Renvoie l'objet code si le code
    est bon, None sinon (une mauvaise saisie incrémente le compteur de tentatives).
    """
    with transaction.atomic():
        candidat = CodeReinitialisation.objects.select_for_update().filter(
            utilisateur=utilisateur, utilise_le__isnull=True,
            expire_le__gt=maintenant, tentatives__lt=MAX_TENTATIVES,
        ).order_by('-cree_le', '-pk').first()
        if candidat is None:
            return None
        if not check_password(code, candidat.code_hache):
            candidat.tentatives += 1
            candidat.save(update_fields=['tentatives'])
            return None
        return candidat


def _valider_nouveau_mot_de_passe(utilisateur, nouveau):
    try:
        validate_password(nouveau, utilisateur)
    except ErreurValidationDjango as erreur:
        raise ErreurMetier(' '.join(erreur.messages), champ='nouveau_mot_de_passe')


def _appliquer_nouveau_mot_de_passe(utilisateur, candidat, nouveau, maintenant):
    """Enregistre le mot de passe, consomme le code, invalide les autres, ferme les sessions."""
    with transaction.atomic():
        utilisateur.set_password(nouveau)
        utilisateur.save(update_fields=['password'])
        candidat.utilise_le = maintenant
        candidat.save(update_fields=['utilise_le'])
        CodeReinitialisation.objects.filter(
            utilisateur=utilisateur, utilise_le__isnull=True,
        ).update(expire_le=maintenant)
        service_sessions.revoquer_jetons(utilisateur)


def confirmer_reinitialisation(email, code, nouveau):
    """
    Réinitialise le mot de passe si le code est bon. Toute cause d'échec (adresse inconnue,
    compte inactif, code faux, expiré, déjà utilisé, trop d'essais) lève la même erreur.
    """
    utilisateur = _compte_actif_par_email(email)
    if utilisateur is None:
        raise ErreurMetier(MESSAGE_CODE_INVALIDE, champ='code')
    maintenant = timezone.now()
    # Hors du bloc atomique de vérification : l'incrément de tentatives doit survivre à l'erreur.
    candidat = _verifier_code(utilisateur, code, maintenant)
    if candidat is None:
        raise ErreurMetier(MESSAGE_CODE_INVALIDE, champ='code')
    _valider_nouveau_mot_de_passe(utilisateur, nouveau)
    _appliquer_nouveau_mot_de_passe(utilisateur, candidat, nouveau, maintenant)
