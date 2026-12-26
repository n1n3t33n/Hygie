"""
Formats partagés des informations d'une réservation montrées aux acteurs des missions
(décision du 22/12/2026) : la même représentation du véhicule et de la zone sert à la liste
des réservations à planifier et au détail de la réservation d'une mission. Aucune requête
ici : l'appelant charge les relations (select_related).
"""


def format_vehicule(vehicule):
    """Véhicule de la réservation, ou None si elle n'en a pas (nom de son type)."""
    if vehicule is None:
        return None
    return {
        'id_vehicule': vehicule.pk,
        'immatriculation': vehicule.immatriculation,
        'type_vehicule': vehicule.type_vehicule.nom,
    }


def format_type_vehicule(type_vehicule):
    """Type de véhicule à laver, toujours connu (décision du 26/12/2026), même sans véhicule."""
    return {'id_type_vehicule': type_vehicule.pk, 'nom': type_vehicule.nom}


def format_zone(zone, *, avec_type=False):
    """Zone du lieu de lavage ; `avec_type` ajoute le type de zone (détail d'une mission)."""
    donnees = {'id_zone': zone.pk, 'nom': zone.nom}
    if avec_type:
        donnees['type_zone'] = zone.type_zone
    return donnees


def format_client_contact(client):
    """Client à contacter : identité et téléphone (détail d'une mission)."""
    utilisateur = client.utilisateur
    return {
        'id': client.pk,
        'nom': utilisateur.last_name,
        'prenom': utilisateur.first_name,
        'telephone': utilisateur.telephone,
    }


def _en_texte(decimal):
    return None if decimal is None else str(decimal)


def format_lieu(reservation):
    """
    Lieu figé sur la réservation (décision du 22/12/2026) : zone, repère et position GPS
    facultative. Le point d'eau n'est pas repris : RG1 le garantit pour toute réservation.
    """
    return {
        'zone': format_zone(reservation.zone, avec_type=True),
        'repere': reservation.repere,
        'latitude': _en_texte(reservation.latitude),
        'longitude': _en_texte(reservation.longitude),
    }


def format_detail_reservation(reservation):
    """
    Détail en lecture seule de la réservation d'une mission : date, créneau, statut, client,
    lieu, type de véhicule et véhicule (décision du 22/12/2026, visible par tous ceux qui voient déjà la
    mission).
    """
    return {
        'date_reservation': reservation.date_reservation,
        'creneau': reservation.creneau,
        'statut': reservation.statut,
        'client': format_client_contact(reservation.client),
        'lieu': format_lieu(reservation),
        'type_vehicule': format_type_vehicule(reservation.type_vehicule),
        'vehicule': format_vehicule(reservation.vehicule),
    }
