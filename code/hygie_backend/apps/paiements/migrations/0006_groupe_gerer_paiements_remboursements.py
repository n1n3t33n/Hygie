from django.apps import apps as apps_reels
from django.contrib.auth.management import create_permissions
from django.db import migrations

NOM_GROUPE = 'Administrateur - Gérer les paiements'
CODENAMES = ['view_remboursement', 'add_remboursement']


def _permissions(apps):
    Permission = apps.get_model('auth', 'Permission')
    return Permission.objects.filter(
        content_type__app_label='paiements', codename__in=CODENAMES,
    )


def ajouter_remboursements_au_groupe(apps, schema_editor):
    """
    Décision du 22/12/2026 (validée par le propriétaire du projet) : le groupe « Gérer les
    paiements » peut aussi voir et enregistrer les remboursements faits hors application. Ni
    modification ni suppression. Les permissions sont forcées avant post_migrate pour pouvoir
    les référencer ici (même principe que 0004).
    """
    create_permissions(apps_reels.get_app_config('paiements'), verbosity=0)
    Group = apps.get_model('auth', 'Group')
    groupe, _ = Group.objects.get_or_create(name=NOM_GROUPE)
    groupe.permissions.add(*_permissions(apps))


def retirer_remboursements_du_groupe(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    groupe = Group.objects.filter(name=NOM_GROUPE).first()
    if groupe is not None:
        groupe.permissions.remove(*_permissions(apps))


class Migration(migrations.Migration):

    dependencies = [
        ('paiements', '0005_remboursement'),
    ]

    operations = [
        migrations.RunPython(ajouter_remboursements_au_groupe, retirer_remboursements_du_groupe),
    ]
