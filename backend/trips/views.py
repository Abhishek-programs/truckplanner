from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.response import Response

from .models import Trip, Stop, DailyLog
from .serializers import TripSerializer, TripCreateSerializer
from .services import compute_trip


def _dec2(val) -> Decimal:
    """Quantize to 2 decimals for DecimalFields."""
    try:
        return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except Exception:
        return Decimal("0.00")


class TripViewSet(viewsets.ViewSet):
    def list(self, request):
        qs = Trip.objects.order_by("-created_at")[:50]
        return Response(TripSerializer(qs, many=True).data)

    def retrieve(self, request, pk=None):
        try:
            trip = Trip.objects.get(pk=pk)
        except Trip.DoesNotExist:
            return Response({"detail": "Not found"}, status=404)
        return Response(TripSerializer(trip).data)

    @transaction.atomic
    def create(self, request):
        # Validate inputs (no DB writes yet)
        s = TripCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        data = s.validated_data

        # Run routing + HOS (Geoapify + logs generator)
        try:
            result = compute_trip(
                data["current_location"],
                data["pickup_location"],
                data["drop_off_location"],
                data["cycle_used_hours"],
            )
        except Exception as e:
            # Bubble up a helpful error
            return Response({"error": str(e)}, status=502)

        # Create Trip row (use your exact model field names)
        trip = Trip.objects.create(
            current_location=data["current_location"],
            pickup_location=data["pickup_location"],
            drop_off_location=data["drop_off_location"],
            cycle_used_hours=data["cycle_used_hours"],
            distance_in_miles=_dec2(result.get("distance_in_miles", 0.0)),
            duration_in_seconds=int(result.get("duration_in_seconds", 0)),
            status="planned",
        )

        # Persist Stops
        seq = 0
        for st in result.get("stops", []):
            stype = st.get("type", "")

            # Skip unknown types and "current" (not in your STOP_TYPES)
            if stype == "current" or stype not in dict(Stop.STOP_TYPES):
                continue

            # Payload may use 'lon' (our service) or 'lng' (some code paths) – support both
            lat = st.get("lat", 0.0)
            lng = st.get("lon", st.get("lng", 0.0))

            Stop.objects.create(
                trip=trip,
                type=stype,
                name=st.get("name", stype.title()),
                lat=float(lat) if lat is not None else 0.0,
                lng=float(lng) if lng is not None else 0.0,
                sequence=seq,
                miles_from_start=_dec2(st.get("mile", 0.0)),
                # eta_iso / etd_iso can be filled later if compute timing
            )
            seq += 1

        # Persist Daily Logs
        for d in result.get("daily_logs", []):  # service key is 'daily_logs'
            DailyLog.objects.create(
                trip=trip,
                day_index=int(d.get("day_index", 0)),
                date_iso=d.get("date_iso"),
                segments=d.get("segments", []),
            )

        return Response(TripSerializer(trip).data, status=status.HTTP_201_CREATED)

    def destroy(self, request, pk=None):
        Trip.objects.filter(pk=pk).delete()
        return Response(status=204)
