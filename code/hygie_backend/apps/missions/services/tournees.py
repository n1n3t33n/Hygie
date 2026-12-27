"""
Règles de gestion de l'entité Tournee (cas d'utilisation « Créer une tournée »).

Décisions provisoires du 22/12/2026 :
  M1 — seul un Chef d'équipe crée une tournée ; il en est le créateur (jamais lu dans la
       requête) ; sa date est au plus tôt aujourd'hui (jour local, Africa/Abidjan) ;
  visibilité — le Chef d'équipe voit ses propres tournées ; l'Administrateur les voit toutes
  (l'accès effectif reste soumis à la permission missions.view_tournee, vérifiée par la
  couche API) ; tout autre profil n'en voit aucune.
"""
from django.utils import timezone
from django.utils.translation import gettext

from apps.comptes.models.agent import Role
from apps.missions.models import Tournee
from apps.reservations.services.exceptions import ErreurMetier

from .exceptions import ActionNonAutorisee


def tournees_accessibles(utilisateur):
    """Tournées qu'un utilisateur a le droit de voir (voir la docstring du module)."""
    role = utilisateur.get_role()
    if role == 'chef_equipe':
        return Tournee.objects.filter(createur=utilisateur.agent)
    if role == 'administrateur':
        return Tournee.objects.all()
    return Tournee.objects.none()


def verifier_tournee(*, createur, date_tournee):
    """M1, sans rien enregistrer (utilisé aussi par le formulaire du back-office)."""
    if createur.role != Role.CHEF_EQUIPE:
        raise ActionNonAutorisee(gettext("Seul un Chef d'équipe peut créer une tournée."))
    if date_tournee < timezone.localdate():
        raise ErreurMetier(
            gettext("La date de la tournée ne peut pas être dans le passé."), champ='date_tournee',
        )


def creer_tournee(*, createur, date_tournee):
    """M1 : seul un Chef d'équipe crée une tournée, datée d'aujourd'hui ou plus tard."""
    verifier_tournee(createur=createur, date_tournee=date_tournee)
    return Tournee.objects.create(createur=createur, date_tournee=date_tournee)
