from rest_framework import serializers
from django.db import transaction
from .models import Trip, Stop, DailyLog
from .services import compute_trip


class StopSerializer(serializers.ModelSerializer):
    class Meta:
        model = Stop
        fields = "__all__"
        read_only_fields = [
            "trip",
            "sequence",
            "miles_from_start",
            "eta_iso",
            "etd_iso",
        ]


class DailyLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = DailyLog
        fields = "__all__"
        read_only_fields = ["trip", "day_index", "date_iso", "segments"]


class TripSerializer(serializers.ModelSerializer):
    stops = StopSerializer(many=True, read_only=True)
    daily_logs = DailyLogSerializer(many=True, read_only=True)

    class Meta:
        model = Trip
        fields = [
            "id",
            "created_at",
            "current_location",
            "pickup_location",
            "drop_off_location",
            "cycle_used_hours",
            "distance_in_miles",
            "duration_in_seconds",
            "status",
            "stops",
            "daily_logs",
        ]


class TripCreateSerializer(serializers.Serializer):
    current_location = serializers.CharField()
    pickup_location = serializers.CharField()
    drop_off_location = serializers.CharField()
    cycle_used_hours = serializers.FloatField(min_value=0)

    def validate(self, data):
        # Edge cases from your spec
        if (
            data["pickup_location"].strip().lower()
            == data["drop_off_location"].strip().lower()
        ):
            raise serializers.ValidationError("Pickup and drop off cannot be the same.")
        if data["cycle_used_hours"] >= 70:
            raise serializers.ValidationError("Cycle hours used must be < 70.")
        return data
