from django.apps import apps as apps_reels
from django.contrib.auth.management import create_permissions
from django.db import migrations

NOM_GROUPE = 'Administrateur - Consulter les missions'
CODENAMES = ['view_tournee', 'view_mission']


def creer_groupe_consulter_missions(apps, schema_editor):
    """
    Capacité « consulter les missions » (22/12/2026) : voir toutes les tournées et toutes les
    missions, en lecture seule — l'Administrateur n'organise ni n'exécute les missions à ce
    stade. Groupe créé par l'app propriétaire des modèles (même principe que paiements/0004) ;
    les permissions sont forcées avant post_migrate pour pouvoir les référencer ici.
    """
    create_permissions(apps_reels.get_app_config('missions'), verbosity=0)

    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')

    permissions = Permission.objects.filter(
        content_type__app_label='missions', codename__in=CODENAMES,
    )
    groupe, _ = Group.objects.get_or_create(name=NOM_GROUPE)
    groupe.permissions.set(permissions)


def supprimer_groupe_consulter_missions(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    Group.objects.filter(name=NOM_GROUPE).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('missions', '0002_initial'),
    ]

    operations = [
        migrations.RunPython(creer_groupe_consulter_missions, supprimer_groupe_consulter_missions),
    ]
