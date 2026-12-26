from django.db import IntegrityError, transaction
from django.utils.translation import gettext

from . import emails as service_emails
from . import lieu as regles_lieu
from . import telephones as service_telephones
from .exceptions import ErreurMetier


def donnees_profil(utilisateur):
    """
    Données du profil de l'utilisateur connecté, selon son rôle métier :
    client (telephone, zone, point_eau_disponible et dernier lieu mémorisé : repere,
    latitude, longitude), agent/chef d'équipe (telephone, role_agent), administrateur
    (groupes).
    """
    role = utilisateur.get_role()
    donnees = {
        'username': utilisateur.username,
        'email': utilisateur.email,
        'nom': utilisateur.last_name,
        'prenom': utilisateur.first_name,
        'role': role,
        'langue': utilisateur.langue,
    }
    if role == 'client':
        client = utilisateur.client
        donnees.update(
            telephone=utilisateur.telephone,
            zone=client.zone_id,
            point_eau_disponible=client.point_eau_disponible,
            repere=client.repere,
            latitude=_en_texte(client.latitude),
            longitude=_en_texte(client.longitude),
        )
    elif role in ('agent', 'chef_equipe'):
        agent = utilisateur.agent
        donnees.update(telephone=utilisateur.telephone, role_agent=agent.role)
    elif role == 'administrateur':
        donnees['groupes'] = sorted(utilisateur.groups.values_list('name', flat=True))
    return donnees


def _en_texte(decimal):
    """Coordonnée au même format que les serializers DRF (chaîne), ou None."""
    return None if decimal is None else str(decimal)


# Décision du 22/12/2026 : champs que l'utilisateur modifie lui-même, par rôle. Le Client
# peut aussi corriger son dernier lieu mémorisé (repere, latitude, longitude).
CHAMPS_COMMUNS = frozenset({'email', 'nom', 'prenom', 'langue'})
CHAMPS_AVEC_TELEPHONE = CHAMPS_COMMUNS | {'telephone'}
CHAMPS_LIEU_CLIENT = ('zone', 'point_eau_disponible', 'repere', 'latitude', 'longitude')
CHAMPS_CLIENT = CHAMPS_AVEC_TELEPHONE | set(CHAMPS_LIEU_CLIENT)


def champs_modifiables(utilisateur):
    """
    Champs que l'utilisateur peut modifier sur son profil : email, nom, prenom et telephone
    pour un Client, un Agent ou un Chef d'équipe ; zone et point_eau_disponible en plus pour
    un Client. Un Administrateur (sans profil téléphone) ou un compte sans profil : email,
    nom, prenom seulement.
    """
    role = utilisateur.get_role()
    if role == 'client':
        return CHAMPS_CLIENT
    if role in ('agent', 'chef_equipe'):
        return CHAMPS_AVEC_TELEPHONE
    return CHAMPS_COMMUNS


def verifier_champs_modifiables(utilisateur, champs_envoyes):
    """
    Refuse tout champ hors de la liste autorisée (username, role, is_active, is_staff...),
    avec un message explicite rattaché au premier champ fautif (-> 400).
    """
    autorises = champs_modifiables(utilisateur)
    for champ in sorted(set(champs_envoyes) - autorises):
        raise ErreurMetier(
            gettext(
                "Le champ « {champ} » n'est pas modifiable. Champs modifiables : {champs}."
            ).format(champ=champ, champs=', '.join(sorted(autorises))),
            champ=champ,
        )


def _appliquer_profil_metier(utilisateur, donnees):
    """Champs portés par le profil Client (zone, point d'eau, dernier lieu)."""
    if utilisateur.get_role() != 'client':
        return
    profil, champs = utilisateur.client, CHAMPS_LIEU_CLIENT
    modifies = [champ for champ in champs if champ in donnees]
    for champ in modifies:
        setattr(profil, champ, donnees[champ])
    if modifies:
        profil.save(update_fields=modifies)


def _lieu_client_verifie(utilisateur, donnees):
    """
    Copie de `donnees` avec le repère nettoyé ; vérifie que les coordonnées résultantes
    (envoyées, sinon celles du profil) vont ensemble.
    """
    if 'repere' in donnees:
        donnees = {**donnees, 'repere': regles_lieu.normaliser_repere(donnees['repere'])}
    if 'latitude' in donnees or 'longitude' in donnees:
        client = utilisateur.client
        regles_lieu.verifier_coordonnees(
            donnees.get('latitude', client.latitude),
            donnees.get('longitude', client.longitude),
        )
    return donnees


def _enregistrer_utilisateur(utilisateur, champs):
    """
    Enregistre ; une adresse ou un numéro pris entre-temps (contrainte en base) devient une
    erreur 400 sur le bon champ.
    """
    try:
        with transaction.atomic():
            utilisateur.save(update_fields=champs)
    except IntegrityError as erreur:
        raise service_telephones.erreur_d_unicite(erreur)


@transaction.atomic
def modifier_profil(utilisateur, donnees):
    """
    Modifie le profil de l'utilisateur connecté (décision du 22/12/2026). `donnees` contient
    des valeurs déjà typées (email valide, zone existante) ; ce service vérifie les champs
    autorisés pour le rôle, le téléphone (non vide, ivoirien, libre : services/telephones.py)
    et que l'e-mail n'est pas déjà pris par un autre compte (insensible à la casse). Tout ou
    rien (transaction).
    """
    verifier_champs_modifiables(utilisateur, donnees)
    if 'telephone' in donnees:
        donnees = {
            **donnees,
            'telephone': service_telephones.telephone_valide_et_libre(
                donnees['telephone'], utilisateur,
            ),
        }
    donnees = _lieu_client_verifie(utilisateur, donnees)
    if 'email' in donnees:
        service_emails.verifier_email_disponible(donnees['email'], utilisateur)
    correspondance = {
        'email': 'email', 'nom': 'last_name', 'prenom': 'first_name', 'telephone': 'telephone',
        'langue': 'langue',
    }
    modifies = [champ for champ in correspondance if champ in donnees]
    for champ in modifies:
        setattr(utilisateur, correspondance[champ], donnees[champ])
    if modifies:
        _enregistrer_utilisateur(utilisateur, [correspondance[c] for c in modifies])
    _appliquer_profil_metier(utilisateur, donnees)
    return utilisateur
