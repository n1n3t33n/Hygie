from django.apps import AppConfig


class BackOfficeConfig(AppConfig):
    """
    Back-office (Réf. 58) : admin Django avec le thème Unfold, pour l'Administrateur et le Chef
    d'équipe. Aucun modèle propre : règles d'accès, connexion, langue et habillage du site.
    Les fiches de chaque entité restent dans le module admin de leur app.
    """
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.back_office'
    label = 'back_office'
    verbose_name = 'Back-office'
