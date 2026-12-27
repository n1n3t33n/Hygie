"""
Accès au back-office (décision du 25/12/2026, Réf. 58).

  B1 — entrent dans le back-office les comptes actifs du personnel (is_staff : Administrateurs
       et superutilisateurs) et les Chefs d'équipe, qui y planifient leurs tournées ; un
       Client ou un agent laveur n'y entre pas. Le rôle Chef d'équipe suffit : passer un agent
       laveur en Chef d'équipe lui ouvre le back-office sans autre réglage ;
  B2 — à l'intérieur, l'Administrateur voit ce que ses groupes de permissions Django lui
       ouvrent ; le Chef d'équipe ne voit que ses tournées et leurs missions (missions/admin),
       avec les mêmes règles que l'API (M1 à M4) ;
  B3 — le back-office reste en français, quelle que soit la langue du navigateur (les
       messages de l'API suivent Accept-Language, voir comptes/services/langues.py).
"""
ROLE_CHEF_EQUIPE = 'chef_equipe'


def est_chef_equipe(utilisateur):
    """Compte connecté dont le profil Agent a le rôle Chef d'équipe."""
    return bool(
        utilisateur.is_authenticated and utilisateur.get_role() == ROLE_CHEF_EQUIPE
    )


def peut_entrer(utilisateur):
    """B1 : compte actif du personnel, ou Chef d'équipe actif."""
    if not utilisateur.is_active:
        return False
    return utilisateur.is_staff or est_chef_equipe(utilisateur)
