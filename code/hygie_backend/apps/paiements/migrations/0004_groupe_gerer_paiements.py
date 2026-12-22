from django.apps import apps as apps_reels
from django.contrib.auth.management import create_permissions
from django.db import migrations

NOM_GROUPE = 'Administrateur - Gérer les paiements'
CODENAMES = ['view_paiement', 'add_paiement']


def creer_groupe_gerer_paiements(apps, schema_editor):
    """
    Capacité « gérer les paiements » (22/12/2026) : voir tous les paiements et enregistrer un
    paiement reçu. Ni modification ni suppression : un paiement fait partie de l'historique
    financier. Groupe créé par l'app propriétaire du modèle (même principe que reservations/0006) ;
    les permissions sont forcées avant post_migrate pour pouvoir les référencer ici.
    """
    create_permissions(apps_reels.get_app_config('paiements'), verbosity=0)

    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')

    permissions = Permission.objects.filter(
        content_type__app_label='paiements', codename__in=CODENAMES,
    )
    groupe, _ = Group.objects.get_or_create(name=NOM_GROUPE)
    groupe.permissions.set(permissions)


def supprimer_groupe_gerer_paiements(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    Group.objects.filter(name=NOM_GROUPE).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('paiements', '0003_paiement_reservation'),
    ]

    operations = [
        migrations.RunPython(creer_groupe_gerer_paiements, supprimer_groupe_gerer_paiements),
    ]
