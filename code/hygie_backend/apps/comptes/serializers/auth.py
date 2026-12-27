from rest_framework_simplejwt.serializers import TokenObtainPairSerializer


class UtilisateurTokenObtainPairSerializer(TokenObtainPairSerializer):
    """
    Ajoute des informations de base dans le payload du token JWT,
    pour éviter un appel API supplémentaire côté mobile/back-office
    juste après la connexion.

    role : calculé via Utilisateur.get_role() ('client' / 'agent' / 'chef_equipe' /
    'administrateur' / None), maintenant que le lien OneToOne Utilisateur <->
    Client/Agent/Administrateur est confirmé.

    identifiant : un seul champ de connexion (décision du 26/12/2026) : téléphone, e-mail ou
    nom d'utilisateur, reconnu par apps/comptes/backends.py.
    """
    username_field = 'identifiant'

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['username'] = user.username
        token['email'] = user.email
        token['telephone'] = user.telephone
        token['is_staff'] = user.is_staff
        token['is_superuser'] = user.is_superuser
        token['role'] = user.get_role()
        return token