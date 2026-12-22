"""Réglages actifs quand tu lances `python manage.py runserver` en local."""
from .base import *
from .base import env   # réimport explicite : rend la dépendance à "env" lisible malgré l'import *

# Lu directement depuis .env (DEBUG=True) plutôt que codé en dur, pour rester cohérent
# avec la valeur réellement présente dans le fichier .env.
DEBUG = env.bool('DEBUG', default=True)

# Hôtes acceptés en local. Par défaut : le PC lui-même et l'émulateur Android (10.0.2.2
# désigne le PC hôte vu depuis l'émulateur). Pour tester sur un vrai téléphone du même Wi-Fi,
# ajouter l'IP locale du PC dans ALLOWED_HOSTS du .env, puis lancer
# `python manage.py runserver 0.0.0.0:8000`.
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['localhost', '127.0.0.1', '10.0.2.2'])

DATABASES = {
    'default': env.db('DATABASE_URL')   # lit DATABASE_URL=postgres://... dans .env
}