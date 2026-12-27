"""
Moyens de paiement configurables (décision du 25/12/2026, Notion Réf. 76).

  MP1 — la liste des moyens actifs est publique, triée par ordre puis par nom : le mobile
        l'affiche avec le montant à payer ; les moyens désactivés ne sont visibles que des
        administrateurs ayant view_moyenpaiement ;
  MP2 — un nouveau paiement, paiement d'abonnement ou remboursement n'utilise qu'un moyen
        actif ; l'historique garde les moyens désactivés depuis ;
  MP3 — un moyen ne se supprime pas, il se désactive (la base refuse la suppression d'un
        moyen déjà utilisé) ; son code ne change pas après la création ;
  MP4 — la gestion est réservée aux administrateurs habilités (groupe « Gérer les tarifs »).
"""
from django.utils.translation import gettext_lazy

from apps.paiements.models import MoyenPaiement
from apps.reservations.services.exceptions import ErreurMetier

MESSAGE_MOYEN_INACTIF = gettext_lazy("Ce moyen de paiement n'est plus accepté.")
MESSAGE_CODE_FIGE = gettext_lazy("Le code d'un moyen de paiement ne change pas après sa création.")


def moyens_visibles(utilisateur):
    """MP1 : tous les moyens pour un administrateur habilité, les seuls moyens actifs sinon."""
    moyens = MoyenPaiement.objects.order_by('ordre', 'nom', 'pk')
    if utilisateur.is_authenticated and utilisateur.has_perm('paiements.view_moyenpaiement'):
        return moyens
    return moyens.filter(actif=True)


def verifier_moyen_utilisable(moyen, champ='mode_paiement'):
    """MP2 : refuse un moyen désactivé pour un nouvel enregistrement."""
    if moyen is not None and not moyen.actif:
        raise ErreurMetier(MESSAGE_MOYEN_INACTIF, champ=champ)
    return moyen


def verifier_code_inchange(moyen, code):
    """MP3 : le code d'un moyen existant ne change pas."""
    if moyen is not None and moyen.pk is not None and code != moyen.code:
        raise ErreurMetier(MESSAGE_CODE_FIGE, champ='code')
    return code
