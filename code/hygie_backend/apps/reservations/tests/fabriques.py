"""
Fabriques de données pour les tests de l'app reservations.

Les objets sont créés directement par l'ORM (sans passer par les services) : chaque test
peut ainsi préparer un état précis, y compris un état que les règles métier interdiraient
de créer aujourd'hui (réservation à une date passée, par exemple).
"""
import datetime
import itertools
from decimal import Decimal

from django.contrib.auth.models import Group
from django.utils import timezone

from apps.comptes.models import Administrateur, Agent, Client, Utilisateur, Zone
from apps.comptes.models.zone import TypeZone
from apps.reservations.models import (
    Abonnement, Creneau, FormuleAbonnement, Reservation, StatutReservation, TypeVehicule, Vehicule,
)
from apps.reservations.services.formules import calculer_prix_mensuel

GROUPE_VEHICULES = 'Administrateur - Consulter les véhicules'
GROUPE_ABONNEMENTS = 'Administrateur - Gérer les abonnements'
GROUPE_RESERVATIONS = 'Administrateur - Gérer les réservations'
GROUPE_TARIFS = 'Administrateur - Gérer les tarifs'
PRIX_PAR_DEFAUT = Decimal('5000.00')
MOT_DE_PASSE = 'MotDePasse-Solide-2026'

_compteur = itertools.count(1)


def aujourd_hui():
    return timezone.localdate()


def dans(jours):
    """Date relative au jour local (Africa/Abidjan) : dans(1) = demain, dans(-1) = hier."""
    return aujourd_hui() + datetime.timedelta(days=jours)


def creer_zone(nom='Riviera Golf'):
    return Zone.objects.create(nom=nom, type_zone=TypeZone.COMPOUND_FERME)


def _creer_utilisateur(prefixe):
    numero = next(_compteur)
    return Utilisateur.objects.create_user(
        username=f'{prefixe}{numero}', password=MOT_DE_PASSE,
        last_name=f'Nom{numero}', first_name=f'Prenom{numero}',
        telephone=f'+22507{numero:08d}',  # un numéro par compte (décision du 26/12/2026)
    )


REPERE_PAR_DEFAUT = 'Villa 12, portail bleu'


def creer_client(point_eau=True, zone=None, repere=REPERE_PAR_DEFAUT):
    """Client avec un dernier lieu mémorisé (repère), repris par défaut à la réservation."""
    return Client.objects.create(
        utilisateur=_creer_utilisateur('client'),
        zone=zone or creer_zone(),
        point_eau_disponible=point_eau,
        repere=repere,
    )


def creer_agent():
    return Agent.objects.create(utilisateur=_creer_utilisateur('agent'))


def creer_administrateur(*groupes):
    """Administrateur « limité » : il n'a que les capacités des groupes donnés."""
    utilisateur = _creer_utilisateur('admin')
    utilisateur.is_staff = True
    utilisateur.save(update_fields=['is_staff'])
    if groupes:
        utilisateur.groups.set(Group.objects.filter(name__in=groupes))
    return Administrateur.objects.create(utilisateur=utilisateur)


def creer_superuser():
    """Le signal de comptes crée automatiquement le profil Administrateur."""
    numero = next(_compteur)
    return Utilisateur.objects.create_superuser(
        username=f'super{numero}', password=MOT_DE_PASSE, email=f'super{numero}@exemple.ci',
    )


def creer_type_vehicule(nom=None, prix=PRIX_PAR_DEFAUT, actif=True):
    """Type proposé par défaut (actif, au prix de 5 000 FCFA) ; prix=None : « à définir »."""
    return TypeVehicule.objects.create(
        nom=nom or f'Type {next(_compteur)}', prix=prix, actif=actif,
    )


def creer_formule(nom=None, lavages_par_mois=4, remise=Decimal('15.00'), actif=True):
    return FormuleAbonnement.objects.create(
        nom=nom or f'Formule {next(_compteur)}',
        lavages_par_mois=lavages_par_mois, remise=remise, actif=actif,
    )


def creer_vehicule(client, immatriculation=None, type_vehicule=None):
    return Vehicule.objects.create(
        client=client,
        immatriculation=immatriculation or f'AB{next(_compteur):04d}CI',
        type_vehicule=type_vehicule or creer_type_vehicule(),
    )


def creer_abonnement(client, debut=None, fin=None, formule=None, type_vehicule=None):
    """Abonnement aux valeurs figées calculées comme le service (F3)."""
    formule = formule or creer_formule()
    type_vehicule = type_vehicule or creer_type_vehicule()
    return Abonnement.objects.create(
        client=client, formule=formule, type_vehicule=type_vehicule,
        lavages_par_mois=formule.lavages_par_mois, remise=formule.remise,
        prix_mensuel=calculer_prix_mensuel(
            lavages_par_mois=formule.lavages_par_mois, remise=formule.remise,
            prix_lavage=type_vehicule.prix,
        ),
        date_debut=debut if debut is not None else aujourd_hui(), date_fin=fin,
    )


def creer_reservation(client, date=None, creneau=Creneau.MATIN,
                      statut=StatutReservation.EN_ATTENTE, **autres):
    """
    Type de véhicule : celui donné, sinon celui du véhicule, sinon un type neuf ; montant : celui
    donné, sinon le prix du type (réservation hors abonnement).
    """
    vehicule = autres.get('vehicule')
    type_vehicule = autres.pop('type_vehicule', None) or (
        vehicule.type_vehicule if vehicule is not None else creer_type_vehicule()
    )
    montant = autres.pop('montant', type_vehicule.prix)
    return Reservation.objects.create(
        client=client, date_reservation=date if date is not None else dans(2),
        creneau=creneau, statut=statut, type_vehicule=type_vehicule, montant=montant, **autres,
    )
