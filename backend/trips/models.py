from django.db import models
from django.core.serializers.json import DjangoJSONEncoder


class Trip(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)

    # Inputs
    current_location = models.CharField(max_length=255)
    pickup_location = models.CharField(max_length=255)
    drop_off_location = models.CharField(max_length=255)
    cycle_used_hours = models.DecimalField(max_digits=5, decimal_places=2)
    distance_in_miles = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True
    )
    duration_in_seconds = models.IntegerField(null=True, blank=True)

    # Store GeoJSON line and geocoder payload for quick retrieval/render
    geometry = models.JSONField(encoder=DjangoJSONEncoder, null=True, blank=True)
    geocoded = models.JSONField(encoder=DjangoJSONEncoder, null=True, blank=True)

    status = models.CharField(
        max_length=32, default="planned"
    )  # planned|in_reset|complete|error

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Trip {self.id}: {self.pickup_location} → {self.drop_off_location}"


class Stop(models.Model):
    STOP_TYPES = [
        ("pickup", "pickup"),
        ("drop_off", "drop_off"),
        ("fuel", "fuel"),
        ("rest", "rest"),
    ]

    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="stops")
    type = models.CharField(max_length=16, choices=STOP_TYPES)
    name = models.CharField(max_length=255)

    # Allow nulls so we can create “placeholder” fuel stops before snapping to the route
    lat = models.FloatField(null=True, blank=True)
    lng = models.FloatField(null=True, blank=True)

    sequence = models.IntegerField()
    miles_from_start = models.DecimalField(max_digits=8, decimal_places=2, default=0)

    eta_iso = models.DateTimeField(null=True, blank=True)
    etd_iso = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["trip_id", "sequence"]
        indexes = [
            models.Index(fields=["trip", "sequence"]),
        ]

    def __str__(self):
        return f"{self.type}@{self.sequence} ({self.name})"


class DailyLog(models.Model):
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="daily_logs")
    day_index = models.IntegerField()  # 0-based
    date_iso = models.DateField()

    # segments = list of { start:"HH:MM", end:"HH:MM", status:"DRIVE|ON_DUTY|OFF_DUTY|SLEEPER", note:str }
    segments = models.JSONField(default=list, encoder=DjangoJSONEncoder)

    class Meta:
        ordering = ["trip_id", "day_index"]
        unique_together = [("trip", "day_index")]

    def __str__(self):
        return f"DailyLog day {self.day_index} for Trip {self.trip_id}"
