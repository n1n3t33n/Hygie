"""
Décision du 26/12/2026 : le téléphone passe du profil (Client, Agent) au compte
(Utilisateur), au format +225 suivi des 10 chiffres, avec un numéro par compte.

Les numéros existants sont copiés après normalisation. Un numéro illisible, ou porté par
plusieurs comptes, arrête la migration avec la liste des comptes à corriger : elle ne choisit
pas à la place de l'Administrateur quel compte garde le numéro.

Les règles de normalisation sont recopiées ici (et non importées de services/telephones.py)
pour que la migration se rejoue à l'identique même si ces règles évoluent (v2 internationale).
"""
import re

from django.db import migrations, models

_SEPARATEURS = re.compile(r'[\s.\-()/]')
_NUMERO_NATIONAL = re.compile(r'[02][0-9]{9}')


def _normaliser(valeur):
    texte = _SEPARATEURS.sub('', (valeur or '').strip())
    for prefixe in ('+225', '00225'):
        if texte.startswith(prefixe):
            texte = texte[len(prefixe):]
            break
    else:
        if texte.startswith('225') and len(texte) == 13:
            texte = texte[3:]
    return '+225' + texte if _NUMERO_NATIONAL.fullmatch(texte) else None


def copier_vers_utilisateur(apps, schema_editor):
    Client = apps.get_model('comptes', 'Client')
    Agent = apps.get_model('comptes', 'Agent')
    profils = [
        *Client.objects.select_related('utilisateur'),
        *Agent.objects.select_related('utilisateur'),
    ]
    numeros, problemes = {}, []
    for profil in profils:
        utilisateur = profil.utilisateur
        numero = _normaliser(profil.telephone)
        if numero is None:
            problemes.append(f"{utilisateur.username} : numéro illisible « {profil.telephone} »")
            continue
        numeros.setdefault(numero, []).append(utilisateur)
    numeros_par_compte = {}
    for numero, comptes in numeros.items():
        for compte in comptes:
            numeros_par_compte.setdefault(compte.username, set()).add(numero)
    for nom, siens in sorted(numeros_par_compte.items()):
        if len(siens) > 1:  # profils Client et Agent sur le même compte, numéros différents
            problemes.append(f"{nom} : plusieurs numéros ({', '.join(sorted(siens))})")
    for numero, comptes in numeros.items():
        if len({c.pk for c in comptes}) > 1:
            noms = ', '.join(sorted(c.username for c in comptes))
            problemes.append(f"{noms} : même numéro {numero}")
    if problemes:
        raise RuntimeError(
            "Migration comptes 0011 arrêtée : un numéro de téléphone doit être lisible "
            "(numéro ivoirien à 10 chiffres) et n'appartenir qu'à un seul compte. Corrigez ces "
            "comptes (back-office ou shell) puis relancez la migration :\n- "
            + '\n- '.join(problemes)
        )
    for numero, comptes in numeros.items():
        utilisateur = comptes[0]
        utilisateur.telephone = numero
        utilisateur.save(update_fields=['telephone'])


def copier_vers_profils(apps, schema_editor):
    Client = apps.get_model('comptes', 'Client')
    Agent = apps.get_model('comptes', 'Agent')
    for modele in (Client, Agent):
        for profil in modele.objects.select_related('utilisateur'):
            profil.telephone = profil.utilisateur.telephone
            profil.save(update_fields=['telephone'])


class Migration(migrations.Migration):

    dependencies = [
        ('auth', '0012_alter_user_first_name_max_length'),
        ('comptes', '0010_code_reinitialisation'),
    ]

    operations = [
        migrations.AddField(
            model_name='utilisateur',
            name='telephone',
            field=models.CharField(blank=True, default='', help_text='Numéro au format +225 suivi des 10 chiffres ; sert aussi à se connecter.', max_length=20),
        ),
        migrations.RunPython(copier_vers_utilisateur, copier_vers_profils),
        # Valeur par défaut posée avant le retrait : au retour arrière, la colonne du profil
        # se recrée sur des lignes existantes avant d'être remplie par copier_vers_profils.
        migrations.AlterField(
            model_name='agent', name='telephone',
            field=models.CharField(max_length=20, default=''),
        ),
        migrations.AlterField(
            model_name='client', name='telephone',
            field=models.CharField(max_length=20, default=''),
        ),
        migrations.RemoveField(
            model_name='agent',
            name='telephone',
        ),
        migrations.RemoveField(
            model_name='client',
            name='telephone',
        ),
        migrations.AddConstraint(
            model_name='utilisateur',
            constraint=models.UniqueConstraint(condition=models.Q(('telephone', ''), _negated=True), fields=('telephone',), name='utilisateur_telephone_unique'),
        ),
        migrations.AddConstraint(
            model_name='utilisateur',
            constraint=models.CheckConstraint(condition=models.Q(('telephone', ''), ('telephone__regex', '^\\+[0-9]{8,15}$'), _connector='OR'), name='utilisateur_telephone_format'),
        ),
    ]
