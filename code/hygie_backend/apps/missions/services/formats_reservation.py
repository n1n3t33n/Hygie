"""
Formats partagés des informations d'une réservation montrées aux acteurs des missions
(décision du 22/12/2026) : la même représentation du véhicule et de la zone sert à la liste
des réservations à planifier et au détail de la réservation d'une mission. Aucune requête
ici : l'appelant charge les relations (select_related).
"""


def format_vehicule(vehicule):
    """Véhicule de la réservation, ou None si elle n'en a pas."""
    if vehicule is None:
        return None
    return {
        'id_vehicule': vehicule.pk,
        'immatriculation': vehicule.immatriculation,
        'type_vehicule': vehicule.type_vehicule,
    }


def format_zone(zone, *, avec_type=False):
    """Zone du client ; `avec_type` ajoute le type de zone (détail d'une mission)."""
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
        'telephone': client.telephone,
    }


def format_detail_reservation(reservation):
    """
    Détail en lecture seule de la réservation d'une mission : date, créneau, statut, client,
    zone, point d'eau et véhicule (décision du 22/12/2026, visible par tous ceux qui voient
    déjà la mission).
    """
    client = reservation.client
    return {
        'date_reservation': reservation.date_reservation,
        'creneau': reservation.creneau,
        'statut': reservation.statut,
        'client': format_client_contact(client),
        'zone': format_zone(client.zone, avec_type=True),
        'point_eau_disponible': client.point_eau_disponible,
        'vehicule': format_vehicule(reservation.vehicule),
    }
