"""
Lieu figé sur la réservation (décision du 22/12/2026) : les réservations existantes
reçoivent la zone actuelle de leur client, seule information de lieu connue jusqu'ici.
Leur repère reste vide. Retour arrière : la colonne est simplement vidée.
"""
from django.db import migrations
from django.db.models import OuterRef, Subquery


def copier_zone_du_client(apps, schema_editor):
    Reservation = apps.get_model('reservations', 'Reservation')
    Client = apps.get_model('comptes', 'Client')
    zone_du_client = Client.objects.filter(pk=OuterRef('client_id')).values('zone_id')[:1]
    Reservation.objects.filter(zone__isnull=True).update(zone_id=Subquery(zone_du_client))


def vider_zone(apps, schema_editor):
    Reservation = apps.get_model('reservations', 'Reservation')
    Reservation.objects.update(zone=None)


class Migration(migrations.Migration):

    dependencies = [
        ('comptes', '0008_client_dernier_lieu'),
        ('reservations', '0008_reservation_lieu'),
    ]

    operations = [
        migrations.RunPython(copier_zone_du_client, vider_zone),
    ]
