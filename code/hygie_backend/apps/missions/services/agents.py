"""
Liste des agents pour le Chef d'équipe (décision du 22/12/2026) : les agents ACTIFS
(compte utilisateur actif), avec, si une date et un créneau sont fournis, leur disponibilité
= pas déjà affecté à une mission de cette date et de ce créneau dont la réservation n'est pas
annulée (règle M3, partagée avec services/missions.py). Sans pagination.
"""
from django.utils.translation import gettext

from apps.comptes.models import Agent
from apps.reservations.models import Creneau
from apps.reservations.services.exceptions import ErreurMetier

from .missions import affectations_du_creneau


def valider_filtre_disponibilite(date, creneau):
    """Date et créneau vont ensemble : les deux ou aucun, sinon 400 ; créneau connu."""
    if (date is None) != (creneau is None):
        raise ErreurMetier(
            gettext("Les paramètres « date » et « creneau » doivent être fournis ensemble."),
            champ='creneau' if creneau is None else 'date',
        )
    if creneau is not None and creneau not in Creneau.values:
        raise ErreurMetier(
            gettext(
                "Créneau inconnu : valeurs possibles {valeurs}."
            ).format(valeurs=', '.join(Creneau.values)), champ='creneau',
        )


def agents_actifs(date=None, creneau=None):
    """
    Agents actifs triés par nom puis prénom, en une ou deux requêtes. Chaque agent est un
    dict {id, nom, prenom, role} ; `disponible` est ajouté si date et créneau sont fournis.
    """
    valider_filtre_disponibilite(date, creneau)
    agents = (
        Agent.objects.filter(utilisateur__is_active=True)
        .select_related('utilisateur')
        .order_by('utilisateur__last_name', 'utilisateur__first_name', 'pk')
    )
    occupes = None
    if date is not None:
        occupes = set(affectations_du_creneau(date, creneau).values_list('agent_id', flat=True))
    resultat = []
    for agent in agents:
        ligne = {
            'id': agent.pk,
            'nom': agent.utilisateur.last_name,
            'prenom': agent.utilisateur.first_name,
            'role': agent.role,
        }
        if occupes is not None:
            ligne['disponible'] = agent.pk not in occupes
        resultat.append(ligne)
    return resultat
