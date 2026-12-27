"""
Où sont rangés les fichiers envoyés (photos des missions) — décision du 24/12/2026 :
  - « disque » (défaut) : dossier media/ du serveur, pour le développement ;
  - « s3 » : un stockage objet compatible S3, Supabase Storage pour les tests en ligne puis la
    production. Changer de fournisseur S3 (Amazon, Cloudflare R2...) ne demande que les variables.

Le bucket reste privé : chaque lien de photo est signé et expire (S3_DUREE_LIENS, en secondes).
Les clés d'accès S3 contournent les règles d'accès de Supabase : serveur uniquement, jamais
dans l'application mobile.
"""
from django.core.exceptions import ImproperlyConfigured

STOCKAGE_DISQUE = 'disque'
STOCKAGE_S3 = 's3'
DUREE_LIENS_PAR_DEFAUT = 3600  # 1 heure

VARIABLES_S3 = {
    'bucket_name': 'S3_BUCKET',
    'endpoint_url': 'S3_ENDPOINT_URL',
    'region_name': 'S3_REGION',
    'access_key': 'S3_ACCESS_KEY_ID',
    'secret_key': 'S3_SECRET_ACCESS_KEY',
}

STATIQUES = {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}
DISQUE = {'BACKEND': 'django.core.files.storage.FileSystemStorage'}


def options_s3(env):
    """Options du stockage S3 lues dans l'environnement ; signale toutes les variables manquantes."""
    valeurs = {option: env.str(variable, default='') for option, variable in VARIABLES_S3.items()}
    manquantes = [VARIABLES_S3[option] for option, valeur in valeurs.items() if not valeur]
    if manquantes:
        raise ImproperlyConfigured(
            "STOCKAGE_FICHIERS=s3 demande ces variables d'environnement : " + ', '.join(manquantes)
        )
    return {
        **valeurs,
        'addressing_style': 'path',      # Supabase : le bucket va dans le chemin, pas dans l'hôte
        'signature_version': 's3v4',
        'file_overwrite': False,         # deux photos de même nom ne s'écrasent jamais
        'querystring_auth': True,        # liens signés : bucket privé
        'querystring_expire': env.int('S3_DUREE_LIENS', default=DUREE_LIENS_PAR_DEFAUT),
    }


def configurer_stockages(env):
    """Valeur du réglage Django STORAGES selon STOCKAGE_FICHIERS (disque ou s3)."""
    mode = env.str('STOCKAGE_FICHIERS', default=STOCKAGE_DISQUE)
    if mode == STOCKAGE_DISQUE:
        fichiers = DISQUE
    elif mode == STOCKAGE_S3:
        fichiers = {'BACKEND': 'storages.backends.s3.S3Storage', 'OPTIONS': options_s3(env)}
    else:
        raise ImproperlyConfigured(
            f"STOCKAGE_FICHIERS doit valoir « {STOCKAGE_DISQUE} » ou « {STOCKAGE_S3} » "
            f"(reçu : « {mode} »)."
        )
    return {'default': fichiers, 'staticfiles': STATIQUES}
