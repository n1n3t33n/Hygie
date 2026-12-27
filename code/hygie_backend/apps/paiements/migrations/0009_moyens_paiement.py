"""
Moyens de paiement configurables (décision du 25/12/2026, Notion Réf. 76) : la liste fixe
Wave / Orange Money / MTN Money devient une table gérée dans le back-office.

Ordre : création de la table, reprise des trois moyens existants (mêmes codes, donc les
paiements déjà enregistrés restent valides), puis clés étrangères sur les colonnes existantes
(mode_paiement, mode), enfin droits de gestion pour le groupe « Gérer les tarifs ».
"""
import django.db.models.deletion
from django.apps import apps as apps_reels
from django.contrib.auth.management import create_permissions
from django.db import migrations, models

MOYENS_EXISTANTS = [
    ('wave', 'Wave', 1),
    ('orange_money', 'Orange Money', 2),
    ('mtn_money', 'MTN Money', 3),
]
NOM_GROUPE = 'Administrateur - Gérer les tarifs'
CODENAMES = ['add_moyenpaiement', 'change_moyenpaiement', 'view_moyenpaiement']


def reprendre_moyens_existants(apps, schema_editor):
    MoyenPaiement = apps.get_model('paiements', 'MoyenPaiement')
    for code, nom, ordre in MOYENS_EXISTANTS:
        MoyenPaiement.objects.get_or_create(code=code, defaults={'nom': nom, 'ordre': ordre})


def droits_du_groupe(apps, schema_editor):
    """MP4 : le groupe qui gère les tarifs gère aussi les moyens de paiement (sans suppression)."""
    create_permissions(apps_reels.get_app_config('paiements'), verbosity=0)
    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')
    groupe, _ = Group.objects.get_or_create(name=NOM_GROUPE)
    groupe.permissions.add(*Permission.objects.filter(
        content_type__app_label='paiements', codename__in=CODENAMES,
    ))


def retirer_droits(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')
    groupe = Group.objects.filter(name=NOM_GROUPE).first()
    if groupe is not None:
        groupe.permissions.remove(*Permission.objects.filter(
            content_type__app_label='paiements', codename__in=CODENAMES,
        ))


class Migration(migrations.Migration):

    dependencies = [
        ('paiements', '0008_groupe_gerer_paiements_abonnement'),
        ('reservations', '0012_groupe_tarifs_types_et_formules'),
    ]

    operations = [
        migrations.CreateModel(
            name='MoyenPaiement',
            fields=[
                ('id_moyen_paiement', models.BigAutoField(primary_key=True, serialize=False)),
                ('code', models.SlugField(help_text='Identifiant stable (lettres minuscules, chiffres, tirets), ex. « wave » ; non modifiable après la création.', max_length=20, unique=True)),
                ('nom', models.CharField(max_length=60, unique=True)),
                ('instructions', models.TextField(blank=True, help_text='Affiché au client : comment payer (numéro, bénéficiaire, référence à indiquer).')),
                ('ordre', models.PositiveSmallIntegerField(default=0, help_text="Ordre d'affichage (croissant).")),
                ('actif', models.BooleanField(default=True)),
            ],
            options={
                'verbose_name': 'Moyen de paiement',
                'verbose_name_plural': 'Moyens de paiement',
                'db_table': 'moyen_paiement',
                'ordering': ['ordre', 'nom'],
            },
        ),
        migrations.RunPython(reprendre_moyens_existants, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='paiement',
            name='mode_paiement',
            field=models.ForeignKey(db_column='mode_paiement', on_delete=django.db.models.deletion.PROTECT, related_name='paiements', to='paiements.moyenpaiement', to_field='code'),
        ),
        migrations.AlterField(
            model_name='paiementabonnement',
            name='mode_paiement',
            field=models.ForeignKey(db_column='mode_paiement', on_delete=django.db.models.deletion.PROTECT, related_name='paiements_abonnement', to='paiements.moyenpaiement', to_field='code'),
        ),
        migrations.AlterField(
            model_name='remboursement',
            name='mode',
            field=models.ForeignKey(db_column='mode', on_delete=django.db.models.deletion.PROTECT, related_name='remboursements', to='paiements.moyenpaiement', to_field='code'),
        ),
        migrations.RunPython(droits_du_groupe, retirer_droits),
    ]
