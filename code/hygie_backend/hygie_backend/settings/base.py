"""
Réglages Django communs à TOUS les environnements (dev et prod).
Les valeurs qui changent selon l'environnement (base de données, DEBUG, hôtes autorisés)
sont dans development.py / production.py, jamais ici.
"""
from pathlib import Path
import environ

from .back_office import UNFOLD  # noqa: F401 (réglages du thème Unfold)
from .stockage import configurer_stockages

# __file__ = .../hygie_backend/hygie_backend/settings/base.py
# .parent      -> settings/
# .parent.parent -> hygie_backend/ (paquet de config)
# .parent.parent.parent -> hygie_backend/ (racine du projet, contient manage.py et .env)
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Lit le fichier .env situé à la racine du projet (à côté de manage.py)
env = environ.Env()
environ.Env.read_env(BASE_DIR / '.env')

SECRET_KEY = env('DJANGO_SECRET_KEY')

# --- Apps Django natives ---
DJANGO_APPS = [
    # Thème Unfold du back-office : avant l'admin ; BasicAppConfig laisse le site à
    # back_office (BackOfficeAdminConfig remplace django.contrib.admin, même admin).
    'unfold.apps.BasicAppConfig',
    'apps.back_office.configuration_admin.BackOfficeAdminConfig',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
]

# --- Bibliothèques tierces ---
THIRD_PARTY_APPS = [
    'rest_framework',          # Django REST Framework
    'drf_spectacular',         # Génération Swagger/Redoc
    'drf_spectacular_sidecar', # Fichiers de Swagger UI et Redoc servis par le backend (sans CDN)
    'corsheaders',             # Autorise les appels cross-origin (Flutter, futur site vitrine)
    'rest_framework_simplejwt.token_blacklist',
]

# --- Nos apps, regroupées dans le dossier apps/ ---
LOCAL_APPS = [
    'apps.back_office',
    'apps.comptes',
    'apps.reservations',
    'apps.paiements',
    'apps.missions',
    'apps.evaluations',
    'apps.pilotage',
    'apps.notifications',
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'corsheaders.middleware.CorsMiddleware',   # doit être avant CommonMiddleware
    'django.contrib.sessions.middleware.SessionMiddleware',
    # Langue de chaque réponse selon Accept-Language (fr par défaut) : après les sessions,
    # avant CommonMiddleware (documentation Django).
    'django.middleware.locale.LocaleMiddleware',
    'apps.back_office.middleware.BackOfficeEnFrancais',  # back-office toujours en français (B3)
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'hygie_backend.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'hygie_backend.wsgi.application'
ASGI_APPLICATION = 'hygie_backend.asgi.application'

# --- Authentification ---
# Modèle unique (AbstractUser), décidé le : profils Client/Agent viendront en OneToOne dessus.
AUTH_USER_MODEL = 'comptes.Utilisateur'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# --- Internationalisation ---
LANGUAGE_CODE = 'fr'
# Langues proposées (Réf. 77) : messages de l'API, notifications et push. Les textes sources
# sont en français ; la traduction anglaise est dans locale/en/LC_MESSAGES/django.po.
LANGUAGES = [('fr', 'Français'), ('en', 'English')]
LOCALE_PATHS = [BASE_DIR / 'locale']
TIME_ZONE = 'Africa/Abidjan'   # fuseau horaire d'Abidjan, cohérent avec RG3 (créneaux 4h-6h30 / 20h-00h)
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'   # cohérent avec BigInt PK du MPD

# --- Django REST Framework + JWT ---
from datetime import timedelta

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    # Taux par portée nommée (ScopedRateThrottle), actifs dans tous les environnements.
    # production.py fusionne ses propres taux avec celui-ci au lieu de le remplacer.
    'DEFAULT_THROTTLE_RATES': {
        # Mot de passe oublié (décision du 22/12/2026) : freine les essais de codes en masse.
        'mot_de_passe_oublie': env('LIMITE_MOT_DE_PASSE_OUBLIE', default='5/minute'),
    },
}

# --- E-mail (mot de passe oublié, décision du 22/12/2026) ---
# EMAIL_URL en développement : « consolemail:// » affiche les e-mails dans la console.
# En production : une URL SMTP, ex. smtp+tls://utilisateur:motdepasse@smtp.exemple.com:587
EMAIL_CONFIG = env.email_url('EMAIL_URL', default='consolemail://')
vars().update(EMAIL_CONFIG)
DEFAULT_FROM_EMAIL = env('DEFAULT_FROM_EMAIL', default='Hygie Sanitaire <no-reply@hygie.ci>')

# --- Notifications push (Firebase Cloud Messaging, décision du 24/12/2026) ---
# Chemin du fichier JSON du compte de service Firebase (secret : jamais dans le dépôt).
# Vide (défaut) : push désactivé, les notifications restent visibles dans l'application.
FCM_FICHIER_IDENTIFIANTS = env('FCM_FICHIER_IDENTIFIANTS', default='')

# Décision du 26/12/2026 : connexion par téléphone, e-mail ou nom d'utilisateur (API et
# back-office). Les permissions restent celles de ModelBackend, dont il hérite.
AUTHENTICATION_BACKENDS = ['apps.comptes.backends.IdentifiantBackend']
# Règle C4 (apps/comptes/services/connexion.py) : mots de passe faux tolérés par identifiant,
# puis durée du blocage.
CONNEXION_ECHECS_MAX = env.int('CONNEXION_ECHECS_MAX', default=5)
CONNEXION_BLOCAGE_MINUTES = env.int('CONNEXION_BLOCAGE_MINUTES', default=15)

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=60),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=30),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
    'TOKEN_OBTAIN_SERIALIZER': 'apps.comptes.serializers.UtilisateurTokenObtainPairSerializer', # est un point d'extension natif de simplejwt : il permet à TokenObtainPairView d'utiliser directement notre serializer personnalisé sans avoir besoin de sous-classer la vue.
    
}

SPECTACULAR_SETTINGS = {
    'TITLE': 'Hygie Sanitaire API',
    'DESCRIPTION': "API du service de lavage automobile à domicile Hygie Sanitaire",
    'VERSION': '1.1.0',
    'SERVE_INCLUDE_SCHEMA': False,
    # Swagger UI et Redoc dans une version figée, servis comme fichiers statiques du backend
    # (drf-spectacular-sidecar) au lieu du CDN jsdelivr en @latest : la documentation ne change
    # pas toute seule et reste lisible sans accès au CDN.
    'SWAGGER_UI_DIST': 'SIDECAR',
    'SWAGGER_UI_FAVICON_HREF': 'SIDECAR',
    'REDOC_DIST': 'SIDECAR',
}

# --- CORS (Flutter mobile + futur site vitrine Next.js) ---
CORS_ALLOWED_ORIGINS = env.list('CORS_ALLOWED_ORIGINS', default=[])

MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'
# Photos des missions : disque (défaut) ou stockage compatible S3 comme Supabase Storage
# (STOCKAGE_FICHIERS=s3, décision du 24/12/2026) ; détails dans settings/stockage.py.
STORAGES = configurer_stockages(env)