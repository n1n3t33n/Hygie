from django.apps import apps as apps_reels
from django.contrib.auth.management import create_permissions
from django.db import migrations

NOM_GROUPE = 'Administrateur - Gérer les tarifs'
CODENAMES = [
    'add_typevehicule', 'change_typevehicule', 'view_typevehicule',
    'add_formuleabonnement', 'change_formuleabonnement', 'view_formuleabonnement',
]


def _permissions(apps):
    Permission = apps.get_model('auth', 'Permission')
    return Permission.objects.filter(
        content_type__app_label='reservations', codename__in=CODENAMES,
    )


def ajouter_au_groupe(apps, schema_editor):
    """
    Décision du 26/12/2026 : le groupe « Gérer les tarifs » gère aussi les types de véhicule
    (et leur prix) et les formules d'abonnement. Pas de suppression : un type ou une formule se
    désactive. Les permissions sont forcées avant post_migrate pour pouvoir les référencer ici
    (même principe que comptes/0007).
    """
    create_permissions(apps_reels.get_app_config('reservations'), verbosity=0)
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
        ('comptes', '0007_groupe_gerer_tarifs'),  # crée le groupe (permissions.set)
        ('reservations', '0011_tarification_types_vehicule'),
    ]

    operations = [
        migrations.RunPython(ajouter_au_groupe, retirer_du_groupe),
    ]
