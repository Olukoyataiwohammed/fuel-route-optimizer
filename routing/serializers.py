
from rest_framework import serializers


class RouteRequestSerializer(serializers.Serializer):
    start_address = serializers.CharField(
        max_length=255,
        required=True
    )

    end_address = serializers.CharField(
        max_length=255,
        required=True
    )

    initial_fuel_gallons = serializers.FloatField(
        required=False,
        default=50,
        min_value=0,
        max_value=50
    )
