from django.apps import apps as apps_reels
from django.contrib.auth.management import create_permissions
from django.db import migrations

NOM_GROUPE = 'Administrateur - Modérer les avis'
CODENAMES = ['view_avis', 'change_avis']


def creer_groupe_moderer_avis(apps, schema_editor):
    """
    Capacité « modérer les avis » (décision du 22/12/2026) : lire tous les avis et pouvoir
    les masquer ou les réafficher. Le groupe « Consulter les évaluations » reste en lecture
    seule. Même principe que 0003 : les permissions sont forcées avant post_migrate.
    """
    create_permissions(apps_reels.get_app_config('evaluations'), verbosity=0)

    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')

    permissions = Permission.objects.filter(
        content_type__app_label='evaluations', codename__in=CODENAMES,
    )
    groupe, _ = Group.objects.get_or_create(name=NOM_GROUPE)
    groupe.permissions.set(permissions)


def supprimer_groupe_moderer_avis(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    Group.objects.filter(name=NOM_GROUPE).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('evaluations', '0004_avis_modification_et_moderation'),
    ]

    operations = [
        migrations.RunPython(creer_groupe_moderer_avis, supprimer_groupe_moderer_avis),
    ]
