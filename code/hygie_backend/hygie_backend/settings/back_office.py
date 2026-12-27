"""
Back-office : admin Django avec le thème Unfold (décision du 25/12/2026, Réf. 58).

La charte d'Hygie Sanitaire est encore à créer (modélisation du mobile, J2). En attendant :
  - couleur principale provisoire « eau » (sarcelle), en 11 nuances de 50 à 950 ;
  - pas de logo : le symbole Material « local_car_wash » le remplace dans la barre latérale.

Une fois la charte arrêtée, il suffit de modifier ce fichier : remplacer COULEUR_PRINCIPALE
par la palette du mobile et renseigner LOGO (fichier placé dans apps/back_office/static/).
Le thème clair ou sombre suit celui de l'appareil, comme les applications.
"""
from django.templatetags.static import static

# Palette provisoire, à aligner sur la charte du mobile (couleur principale des applications).
COULEUR_PRINCIPALE = {
    '50': '#f0fdfa',
    '100': '#ccfbf1',
    '200': '#99f6e4',
    '300': '#5eead4',
    '400': '#2dd4bf',
    '500': '#14b8a6',
    '600': '#0d9488',
    '700': '#0f766e',
    '800': '#115e59',
    '900': '#134e4a',
    '950': '#042f2e',
}

# Chemin du logo dans les fichiers statiques (ex. 'back_office/logo.svg'), None tant qu'il
# n'existe pas.
LOGO = None


def _logo(request):
    return static(LOGO)


UNFOLD = {
    'SITE_TITLE': 'Hygie Sanitaire',
    'SITE_HEADER': 'Hygie Sanitaire',
    'SITE_SUBHEADER': 'Back-office',
    'SITE_SYMBOL': 'local_car_wash',
    'SITE_URL': '/admin/',
    'SHOW_VIEW_ON_SITE': False,
    'ENVIRONMENT': 'apps.back_office.environnement.badge',
    'LOGIN': {'form': 'apps.back_office.forms.FormulaireConnexion'},
    'COLORS': {'primary': COULEUR_PRINCIPALE},
    'SIDEBAR': {'show_search': True, 'show_all_applications': True},
}

if LOGO:
    UNFOLD['SITE_LOGO'] = _logo
