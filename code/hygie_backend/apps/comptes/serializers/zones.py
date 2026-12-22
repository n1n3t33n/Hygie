from rest_framework import serializers

from apps.comptes.models.zone import Zone


class ZoneSerializer(serializers.ModelSerializer):
    """Zone desservie (Réf. 65). Aucune règle métier ici : voir services/zones.py."""

    class Meta:
        model = Zone
        fields = ['id_zone', 'nom', 'type_zone']
        read_only_fields = ['id_zone']
