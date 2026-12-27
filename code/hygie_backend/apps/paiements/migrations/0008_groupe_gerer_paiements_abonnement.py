from django.apps import apps as apps_reels
from django.contrib.auth.management import create_permissions
from django.db import migrations

NOM_GROUPE = 'Administrateur - Gérer les paiements'
CODENAMES = ['view_paiementabonnement', 'add_paiementabonnement']


def _permissions(apps):
    Permission = apps.get_model('auth', 'Permission')
    return Permission.objects.filter(
        content_type__app_label='paiements', codename__in=CODENAMES,
    )


def ajouter_au_groupe(apps, schema_editor):
    """
    Décision du 26/12/2026 : le groupe « Gérer les paiements » enregistre aussi le paiement
    mensuel des abonnements. Ni modification ni suppression (même principe que 0006).
    """
    create_permissions(apps_reels.get_app_config('paiements'), verbosity=0)
    Group = apps.get_model('auth', 'Group')
    groupe, _ = Group.objects.get_or_create(name=NOM_GROUPE)
    groupe.permissions.add(*_permissions(apps))


def retirer_du_groupe(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    groupe = Group.objects.filter(name=NOM_GROUPE).first()
    if groupe is not None:
        groupe.permissions.remove(*_permissions(apps))


class Migration(migrations.Migration):

    dependencies = [
        ('paiements', '0007_paiement_abonnement'),
    ]

    operations = [
        migrations.RunPython(ajouter_au_groupe, retirer_du_groupe),
    ]
