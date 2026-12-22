from django.apps import apps as apps_reels
from django.contrib.auth.management import create_permissions
from django.db import migrations

NOM_GROUPE = 'Administrateur - Consulter les évaluations'
CODENAMES = ['view_avis', 'view_signalement']


def creer_groupe_consulter_evaluations(apps, schema_editor):
    """
    Capacité « consulter les évaluations » (22/12/2026) : lecture seule de tous les avis et
    signalements. Groupe créé par l'app propriétaire des modèles (même principe que
    reservations/0006) ; les permissions sont forcées avant post_migrate pour pouvoir les
    référencer ici.
    """
    create_permissions(apps_reels.get_app_config('evaluations'), verbosity=0)

    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')

    permissions = Permission.objects.filter(
        content_type__app_label='evaluations', codename__in=CODENAMES,
    )
    groupe, _ = Group.objects.get_or_create(name=NOM_GROUPE)
    groupe.permissions.set(permissions)


def supprimer_groupe_consulter_evaluations(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    Group.objects.filter(name=NOM_GROUPE).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('evaluations', '0002_initial'),
    ]

    operations = [
        migrations.RunPython(
            creer_groupe_consulter_evaluations, supprimer_groupe_consulter_evaluations,
        ),
    ]
