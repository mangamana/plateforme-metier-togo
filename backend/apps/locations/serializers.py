from rest_framework import serializers

from .models import Location


class LocationSerializer(serializers.ModelSerializer):
    parent_id = serializers.IntegerField(read_only=True)
    path_label = serializers.CharField(read_only=True)
    location_type_label = serializers.CharField(source="get_location_type_display", read_only=True)

    class Meta:
        model = Location
        fields = ["id", "name", "location_type", "location_type_label", "parent_id", "country_code", "path_label"]
