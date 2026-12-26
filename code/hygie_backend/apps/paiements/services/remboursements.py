"""
Règles de gestion de l'entité Remboursement. Décision du 22/12/2026 (validée par le propriétaire
du projet) : le remboursement est fait à la main par Hygie, hors application ; l'Administrateur
habilité l'enregistre ici pour que l'historique et les statistiques restent justes. Aucune règle
automatique selon le motif d'annulation.

  R1 — la somme des remboursements d'un paiement ne dépasse jamais son montant (le paiement est
       verrouillé pendant la vérification, comme la réservation dans services/paiements.py) ;
  R2 — remboursement possible quel que soit le statut de la réservation (le plus souvent
       annulée, mais un geste commercial sur une réservation terminée est permis) ;
  R3 — un remboursement ne change PAS le statut de la réservation ;
  R4 — un remboursement n'est ni modifiable ni supprimable (traçabilité) ;
  date de remboursement par défaut « maintenant », jamais dans le futur ; motif obligatoire ;
  montant strictement positif.
"""
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from django.utils.translation import gettext

from apps.paiements.models import Paiement, Remboursement
from apps.reservations.services.exceptions import ErreurMetier

from . import moyens_paiement as service_moyens

MONTANT_MINIMUM = Decimal('0')


def remboursements_accessibles(utilisateur):
    """
    Remboursements qu'un utilisateur a le droit de voir (même visibilité que les paiements) :
      - Client         : ceux de ses paiements ;
      - Administrateur : tous (l'accès effectif reste soumis à view_remboursement) ;
      - tout autre cas : aucun.
    """
    role = utilisateur.get_role()
    if role == 'client':
        queryset = Remboursement.objects.filter(paiement__reservation__client=utilisateur.client)
    elif role == 'administrateur':
        queryset = Remboursement.objects.all()
    else:
        return Remboursement.objects.none()
    return queryset.select_related('paiement')


def montant_deja_rembourse(paiement):
    """Somme des remboursements déjà enregistrés pour ce paiement."""
    return paiement.remboursements.aggregate(total=Sum('montant'))['total'] or Decimal('0')


def verifier_remboursement(*, paiement, montant, motif, date_remboursement=None):
    """Contrôles R1 et champs, sans rien enregistrer. Le paiement doit être verrouillé."""
    if montant is None or montant <= MONTANT_MINIMUM:
        raise ErreurMetier(gettext("Le montant doit être strictement positif."), champ='montant')
    if not (motif or '').strip():
        raise ErreurMetier(gettext("Le motif du remboursement est obligatoire."), champ='motif')
    if date_remboursement is not None and date_remboursement > timezone.now():
        raise ErreurMetier(
            gettext(
                "La date de remboursement ne peut pas être dans le futur."
            ), champ='date_remboursement',
        )
    reste = paiement.montant - montant_deja_rembourse(paiement)
    if montant > reste:
        raise ErreurMetier(
            gettext(
                "Le remboursement dépasse le montant remboursable de ce paiement ({reste:.2f} "
                "FCFA restants)."
            ).format(reste=reste),
            champ='montant',
        )


def enregistrer_remboursement(
    *, paiement, montant, mode, motif, enregistre_par, date_remboursement=None,
):
    """Enregistre un remboursement déjà effectué hors application (R1 à R4)."""
    service_moyens.verifier_moyen_utilisable(mode, champ='mode')
    with transaction.atomic():
        courant = Paiement.objects.select_for_update().get(pk=paiement.pk)
        verifier_remboursement(
            paiement=courant, montant=montant, motif=motif, date_remboursement=date_remboursement,
        )
        return Remboursement.objects.create(
            paiement=courant,
            montant=montant,
            mode=mode,
            motif=motif.strip(),
            date_remboursement=date_remboursement or timezone.now(),
            enregistre_par=enregistre_par,
        )
