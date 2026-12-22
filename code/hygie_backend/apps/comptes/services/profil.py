def donnees_profil(utilisateur):
    """
    Données du profil de l'utilisateur connecté, selon son rôle métier :
    client (telephone, zone, point_eau_disponible), agent/chef d'équipe (telephone,
    role_agent), administrateur (groupes). Lecture seule.
    """
    role = utilisateur.get_role()
    donnees = {
        'username': utilisateur.username,
        'email': utilisateur.email,
        'nom': utilisateur.last_name,
        'prenom': utilisateur.first_name,
        'role': role,
    }
    if role == 'client':
        client = utilisateur.client
        donnees.update(
            telephone=client.telephone,
            zone=client.zone_id,
            point_eau_disponible=client.point_eau_disponible,
        )
    elif role in ('agent', 'chef_equipe'):
        agent = utilisateur.agent
        donnees.update(telephone=agent.telephone, role_agent=agent.role)
    elif role == 'administrateur':
        donnees['groupes'] = sorted(utilisateur.groups.values_list('name', flat=True))
    return donnees
