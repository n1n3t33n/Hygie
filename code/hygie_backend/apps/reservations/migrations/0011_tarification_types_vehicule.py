"""
Tarification par type de véhicule et formules d'abonnement (décision du 26/12/2026).

  - Les types de véhicule deviennent une table administrable. Les véhicules existants sont
    convertis : chaque type déjà utilisé devient une ligne de la table, SANS prix (à fixer
    par l'administrateur ; un type sans prix n'est pas réservable). Aucun prix n'est inventé.
  - Les fréquences d'abonnement en dur sont remplacées par des formules administrables, et
    chaque réservation porte désormais un type de véhicule et un montant figé.
    Ces valeurs ne peuvent pas être déduites des anciennes données sans inventer de prix :
    la migration s'arrête donc avec un message clair s'il existe déjà des abonnements ou des
    réservations (aucune base de production n'en contient à cette date).
"""
import django.db.models.deletion
import django.db.models.functions.text
from django.db import migrations, models

# Libellés des anciens choix en dur (TypeVehicule.choices avant cette migration), pour
# nommer les types repris des véhicules existants.
ANCIENS_LIBELLES = {
    'citadine': 'Citadine',
    'berline': 'Berline',
    'suv_4x4': 'SUV / 4x4',
    'utilitaire': 'Utilitaire',
}


def refuser_anciennes_donnees(apps, schema_editor):
    Abonnement = apps.get_model('reservations', 'Abonnement')
    Reservation = apps.get_model('reservations', 'Reservation')
    nb_abonnements, nb_reservations = Abonnement.objects.count(), Reservation.objects.count()
    if nb_abonnements or nb_reservations:
        raise RuntimeError(
            "Migration de la tarification impossible : la base contient déjà "
            f"{nb_abonnements} abonnement(s) et {nb_reservations} réservation(s), dont le "
            "prix ne peut pas être déduit sans l'inventer. Convertissez-les à la main "
            "(formule, type de véhicule, montant) avant de relancer la migration."
        )


def convertir_types_des_vehicules(apps, schema_editor):
    Vehicule = apps.get_model('reservations', 'Vehicule')
    TypeVehicule = apps.get_model('reservations', 'TypeVehicule')
    codes = Vehicule.objects.order_by().values_list('type_vehicule', flat=True).distinct()
    for code in codes:
        type_repris, _ = TypeVehicule.objects.get_or_create(
            nom=ANCIENS_LIBELLES.get(code, code), defaults={'prix': None, 'actif': True},
        )
        Vehicule.objects.filter(type_vehicule=code).update(type_vehicule_nouveau=type_repris)


def restaurer_types_des_vehicules(apps, schema_editor):
    Vehicule = apps.get_model('reservations', 'Vehicule')
    codes = {libelle: code for code, libelle in ANCIENS_LIBELLES.items()}
    for vehicule in Vehicule.objects.select_related('type_vehicule_nouveau'):
        nom = vehicule.type_vehicule_nouveau.nom
        vehicule.type_vehicule = codes.get(nom, nom[:20].lower())
        vehicule.save(update_fields=['type_vehicule'])


class Migration(migrations.Migration):

    dependencies = [
        ('reservations', '0010_reservation_zone_obligatoire'),
    ]

    operations = [
        migrations.RunPython(refuser_anciennes_donnees, migrations.RunPython.noop),
        migrations.CreateModel(
            name='TypeVehicule',
            fields=[
                ('id_type_vehicule', models.BigAutoField(primary_key=True, serialize=False)),
                ('nom', models.CharField(max_length=50)),
                ('prix', models.DecimalField(
                    blank=True, decimal_places=2, max_digits=10, null=True,
                    help_text="Prix d'un lavage en FCFA. Vide : à définir, le type n'est pas réservable.",
                )),
                ('actif', models.BooleanField(default=True)),
            ],
            options={
                'verbose_name': 'Type de véhicule',
                'verbose_name_plural': 'Types de véhicule',
                'db_table': 'type_vehicule',
                'ordering': ['nom'],
                'constraints': [
                    models.UniqueConstraint(
                        django.db.models.functions.text.Lower('nom'),
                        name='type_vehicule_nom_unique_insensible_casse',
                    ),
                    models.CheckConstraint(
                        condition=models.Q(('prix__isnull', True), ('prix__gt', 0), _connector='OR'),
                        name='type_vehicule_prix_positif',
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name='FormuleAbonnement',
            fields=[
                ('id_formule', models.BigAutoField(primary_key=True, serialize=False)),
                ('nom', models.CharField(max_length=100)),
                ('description', models.TextField(blank=True)),
                ('lavages_par_mois', models.PositiveSmallIntegerField()),
                ('remise', models.DecimalField(
                    decimal_places=2, default=0, max_digits=5,
                    help_text='Remise en % sur le prix des lavages compris (0 à moins de 100).',
                )),
                ('actif', models.BooleanField(default=True)),
            ],
            options={
                'verbose_name': "Formule d'abonnement",
                'verbose_name_plural': "Formules d'abonnement",
                'db_table': 'formule_abonnement',
                'constraints': [
                    models.UniqueConstraint(
                        django.db.models.functions.text.Lower('nom'),
                        name='formule_nom_unique_insensible_casse',
                    ),
                    models.CheckConstraint(
                        condition=models.Q(('lavages_par_mois__gte', 1)),
                        name='formule_au_moins_un_lavage',
                    ),
                    models.CheckConstraint(
                        condition=models.Q(('remise__gte', 0), ('remise__lt', 100)),
                        name='formule_remise_valide',
                    ),
                ],
            },
        ),
        # Véhicule : la valeur texte devient une clé vers la table des types.
        migrations.AddField(
            model_name='vehicule',
            name='type_vehicule_nouveau',
            field=models.ForeignKey(
                null=True, on_delete=django.db.models.deletion.PROTECT, related_name='+',
                to='reservations.typevehicule',
            ),
        ),
        migrations.RunPython(convertir_types_des_vehicules, restaurer_types_des_vehicules),
        migrations.RemoveField(model_name='vehicule', name='type_vehicule'),
        migrations.RenameField(
            model_name='vehicule', old_name='type_vehicule_nouveau', new_name='type_vehicule',
        ),
        migrations.AlterField(
            model_name='vehicule',
            name='type_vehicule',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT, related_name='vehicules',
                to='reservations.typevehicule',
            ),
        ),
        # Abonnement : formule et type choisis, valeurs du forfait figées (tables vides,
        # vérifié par la première opération).
        migrations.RemoveField(model_name='abonnement', name='frequence'),
        migrations.AddField(
            model_name='abonnement',
            name='formule',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT, related_name='abonnements',
                to='reservations.formuleabonnement',
            ),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='abonnement',
            name='type_vehicule',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT, related_name='abonnements',
                to='reservations.typevehicule',
            ),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='abonnement',
            name='lavages_par_mois',
            field=models.PositiveSmallIntegerField(),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='abonnement',
            name='remise',
            field=models.DecimalField(decimal_places=2, max_digits=5),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='abonnement',
            name='prix_mensuel',
            field=models.DecimalField(decimal_places=2, max_digits=10),
            preserve_default=False,
        ),
        migrations.AddConstraint(
            model_name='abonnement',
            constraint=models.CheckConstraint(
                condition=models.Q(('lavages_par_mois__gte', 1)),
                name='abonnement_au_moins_un_lavage',
            ),
        ),
        migrations.AddConstraint(
            model_name='abonnement',
            constraint=models.CheckConstraint(
                condition=models.Q(('prix_mensuel__gte', 0)),
                name='abonnement_prix_mensuel_positif',
            ),
        ),
        # Réservation : type obligatoire et montant figé.
        migrations.AddField(
            model_name='reservation',
            name='type_vehicule',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT, related_name='reservations',
                to='reservations.typevehicule',
            ),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='reservation',
            name='montant',
            field=models.DecimalField(decimal_places=2, max_digits=10),
            preserve_default=False,
        ),
        migrations.AddConstraint(
            model_name='reservation',
            constraint=models.CheckConstraint(
                condition=models.Q(('montant__gte', 0)), name='reservation_montant_positif',
            ),
        ),
    ]
