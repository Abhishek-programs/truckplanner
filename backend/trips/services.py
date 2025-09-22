import os, math, requests
from datetime import datetime, timedelta
from dateutil.tz import tzlocal

HOS = {
    "MAX_DRIVE_DAY": 11,  # hours
    "MAX_DUTY_DAY": 14,  # hours
    "BREAK_AFTER_DRIVE": 8,  # hours driving requires 30 min break
    "CYCLE_MAX": 70,  # hours in 8 days
    "RESET_HOURS": 34,  # hours
    "FUEL_EVERY_MILES": 1000,  # miles
    "PU_DO_MINUTES": 60,  # pickup/drop_off duty time
    "BREAK_MINUTES": 30,  # 30-minute break
}

GEOAPIFY_KEY = os.getenv("GEOAPIFY_KEY")


class GeoapifyError(RuntimeError):
    pass


# ---------- Geocoding ----------
def geoapify_geocode(place: str):
    """
    Forward geocode a free-form place string with Geoapify.
    Returns: {name, lat, lon}
    """
    if not GEOAPIFY_KEY:
        raise GeoapifyError("GEOAPIFY_KEY not set")
    url = "https://api.geoapify.com/v1/geocode/search"
    params = {"text": place, "limit": 1, "format": "json", "apiKey": GEOAPIFY_KEY}
    r = requests.get(url, params=params, timeout=20)
    try:
        r.raise_for_status()
    except requests.HTTPError as e:
        raise GeoapifyError(
            f"Geocode HTTP error: {e.response.status_code} {e.response.text}"
        ) from e

    payload = r.json()
    results = payload.get("results") or []
    if not results:
        raise GeoapifyError(f"Geocode returned no results for: {place}")
    top = results[0]
    return {
        "name": top.get("formatted", place),
        "lat": float(top["lat"]),
        "lon": float(top["lon"]),  # keep 'lon' everywhere
    }


# ---------- Routing ----------
def geoapify_directions(coords, mode: str = "truck"):
    """
    Route between waypoints using Geoapify Routing API.
    Returns: (distance_in_miles, duration_in_seconds, geometry_GeoJSON)

    IMPORTANT: waypoints must be in 'lat,lon' order.
    """
    if not GEOAPIFY_KEY:
        raise GeoapifyError("GEOAPIFY_KEY not set")
    if not coords or len(coords) < 2:
        raise ValueError("At least 2 waypoints required for routing")

    waypoints = "|".join(f"{c['lat']:.6f},{c['lon']:.6f}" for c in coords)

    url = "https://api.geoapify.com/v1/routing"
    params = {
        "waypoints": waypoints,
        "mode": mode,
        "details": "route",
        "apiKey": GEOAPIFY_KEY,
    }
    r = requests.get(url, params=params, timeout=30)

    try:
        r.raise_for_status()
    except requests.HTTPError as e:
        raise GeoapifyError(
            f"Routing failed. Status={r.status_code}, Response={r.text}, Params={params}"
        ) from e

    j = r.json()
    features = j.get("features") or []
    if not features:
        raise GeoapifyError(
            f"Routing returned no features. Params sent: {params}. Response: {j}"
        )

    feat = features[0]
    geometry = feat.get("geometry")
    props = feat.get("properties") or {}
    if geometry is None or "distance" not in props or "time" not in props:
        raise GeoapifyError(f"Routing response missing expected fields: {j}")

    distance_in_miles = float(props["distance"]) / 1609.344  # meters -> miles
    duration_in_seconds = int(props["time"])  # seconds
    return distance_in_miles, duration_in_seconds, geometry


def plan_fuel_stops(total_miles: float):
    if total_miles <= HOS["FUEL_EVERY_MILES"]:
        return []
    count = math.floor(total_miles / HOS["FUEL_EVERY_MILES"])
    return [HOS["FUEL_EVERY_MILES"] * i for i in range(1, count + 1)]


def format_hhmm(minutes: int):
    h = minutes // 60
    m = minutes % 60
    return f"{int(h):02d}:{int(m):02d}"


def _last_end_or(day_segments, fallback_dt):
    """Helper to get the end of last segment or a fallback datetime."""
    if day_segments:
        return day_segments[-1]["end"]
    return fallback_dt


def generate_logs(
    distance_in_miles, duration_in_seconds, cycle_used_hours, start_dt=None
):
    """
    Convert trip duration into day-by-day HOS-compliant segments.
    Adds 60min pickup duty at start and 60min drop off duty at end.
    Inserts 30min break after 8h driving. Enforces 11h drive / 14h duty.
    Enforces 70h/8-day; inserts 34h reset if exceeded.
    """
    if start_dt is None:
        start_dt = datetime.now(tzlocal()).replace(second=0, microsecond=0)

    remaining_drive_minutes = max(0, math.ceil(duration_in_seconds / 60))
    day_logs = []
    cycle_used = float(cycle_used_hours or 0)
    day_index = 0
    cursor = start_dt
    pu_minutes = HOS["PU_DO_MINUTES"]

    while remaining_drive_minutes > 0 or day_index == 0:
        day_start = (
            cursor
            if day_index == 0
            else (cursor + timedelta(days=1)).replace(
                hour=6, minute=0, second=0, microsecond=0
            )
        )
        segments = []
        duty_used = 0.0
        drive_used = 0.0

        # Day 0 pickup on-duty
        if day_index == 0:
            seg_start = day_start
            seg_end = seg_start + timedelta(minutes=pu_minutes)
            segments.append(
                {
                    "start": seg_start,
                    "end": seg_end,
                    "status": "ON_DUTY",
                    "note": "Pickup",
                }
            )
            duty_used += pu_minutes / 60.0
            cursor = seg_end

        # Driving loop for the day
        while remaining_drive_minutes > 0:
            # 70h/8d check BEFORE adding more duty
            if cycle_used + (1 / 60.0) > HOS["CYCLE_MAX"]:
                reset_start = _last_end_or(segments, day_start)
                seg_end = reset_start + timedelta(hours=HOS["RESET_HOURS"])
                segments.append(
                    {
                        "start": reset_start,
                        "end": seg_end,
                        "status": "OFF_DUTY",
                        "note": "34-hr Reset",
                    }
                )
                cycle_used = 0.0
                cursor = seg_end
                break  # end this "day", continue after reset

            if duty_used >= HOS["MAX_DUTY_DAY"]:
                break

            # Remaining capacity for today
            drive_left_today = min(
                (HOS["MAX_DRIVE_DAY"] - drive_used) * 60.0,  # drive cap
                (HOS["MAX_DUTY_DAY"] - duty_used) * 60.0,  # duty cap
                remaining_drive_minutes,
            )
            if drive_left_today <= 0:
                break

            # Enforce 30-min break by/before reaching 8h driving
            already_had_break = any(
                s["status"] == "OFF_DUTY" and s["note"] == "30-min Break"
                for s in segments
            )
            if (drive_used * 60.0) >= (
                HOS["BREAK_AFTER_DRIVE"] * 60.0
            ) and not already_had_break:
                seg_start = _last_end_or(segments, day_start)
                seg_end = seg_start + timedelta(minutes=HOS["BREAK_MINUTES"])
                segments.append(
                    {
                        "start": seg_start,
                        "end": seg_end,
                        "status": "OFF_DUTY",
                        "note": "30-min Break",
                    }
                )
                duty_used += HOS["BREAK_MINUTES"] / 60.0
                cursor = seg_end
                continue

            seg_start = _last_end_or(segments, day_start)

            # Limit a drive chunk up to the moment just before break is required
            if (drive_used < 8.0) and not already_had_break:
                max_until_8h = int((8.0 - drive_used) * 60.0)
                drive_chunk = int(
                    min(drive_left_today, max(1, max_until_8h))
                )  # at least 1 minute
            else:
                drive_chunk = int(min(drive_left_today, drive_left_today))

            seg_end = seg_start + timedelta(minutes=drive_chunk)
            segments.append(
                {"start": seg_start, "end": seg_end, "status": "DRIVE", "note": ""}
            )

            remaining_drive_minutes -= drive_chunk
            drive_used += drive_chunk / 60.0
            duty_used += drive_chunk / 60.0
            cycle_used += drive_chunk / 60.0
            cursor = seg_end

            # If we just reached 8h drive and still can drive more today, insert the break
            already_had_break = any(
                s["status"] == "OFF_DUTY" and s["note"] == "30-min Break"
                for s in segments
            )
            if (
                (drive_used >= 8.0)
                and (drive_used < HOS["MAX_DRIVE_DAY"])
                and not already_had_break
            ):
                seg_start = cursor
                seg_end = seg_start + timedelta(minutes=HOS["BREAK_MINUTES"])
                segments.append(
                    {
                        "start": seg_start,
                        "end": seg_end,
                        "status": "OFF_DUTY",
                        "note": "30-min Break",
                    }
                )
                duty_used += HOS["BREAK_MINUTES"] / 60.0
                cursor = seg_end

            if drive_used >= HOS["MAX_DRIVE_DAY"] or duty_used >= HOS["MAX_DUTY_DAY"]:
                break

        # If the trip finished today, add drop off on-duty
        if remaining_drive_minutes <= 0:
            seg_start = cursor
            seg_end = seg_start + timedelta(minutes=HOS["PU_DO_MINUTES"])
            segments.append(
                {
                    "start": seg_start,
                    "end": seg_end,
                    "status": "ON_DUTY",
                    "note": "Drop Off",
                }
            )
            duty_used += HOS["PU_DO_MINUTES"] / 60.0
            cursor = seg_end

        # Finalize day record
        date_iso = day_start.date()
        day_logs.append(
            {
                "day_index": day_index,
                "date_iso": str(date_iso),
                "segments": [
                    {
                        "start": s["start"].strftime("%H:%M"),
                        "end": s["end"].strftime("%H:%M"),
                        "status": s["status"],
                        "note": s["note"],
                    }
                    for s in segments
                ],
            }
        )

        day_index += 1

        # If there is more driving to do, jump to next day 06:00
        if remaining_drive_minutes > 0:
            cursor = (cursor + timedelta(days=1)).replace(
                hour=6, minute=0, second=0, microsecond=0
            )

    return day_logs


def compute_trip(
    current_location, pickup_location, drop_off_location, cycle_used_hours
):
    # --- Geocode ---
    cur = geoapify_geocode(current_location)
    pick_up = geoapify_geocode(pickup_location)
    drop_off = geoapify_geocode(drop_off_location)

    def _label(g):
        return g.get("name") or f"{g['lat']},{g['lon']}"

    # --- Directions: full route (ensure lon,lat order used inside helper) ---
    total_miles, total_seconds, geometry = geoapify_directions(
        [cur, pick_up, drop_off], mode="drive"
    )

    # --- Leg for pickup mile ---
    leg1_miles, _, _ = geoapify_directions([cur, pick_up], mode="drive")

    # --- Fuel stops ---
    fuel_markers = plan_fuel_stops(total_miles)

    # --- Logs ---
    daily_logs = generate_logs(total_miles, total_seconds, cycle_used_hours)

    # --- Stops list ---
    stops = [
        {
            "type": "current",
            "name": _label(cur),
            "lat": cur["lat"],
            "lon": cur["lon"],
            "mile": 0.0,
        },
        {
            "type": "pickup",
            "name": _label(pick_up),
            "lat": pick_up["lat"],
            "lon": pick_up["lon"],
            "mile": float(leg1_miles),
        },
        *[
            {
                "type": "fuel",
                "name": f"Fuel stop at ~{int(m)} mi",
                "lat": None,
                "lon": None,
                "mile": float(m),
            }
            for m in fuel_markers
        ],
        {
            "type": "drop_off",
            "name": _label(drop_off),
            "lat": drop_off["lat"],
            "lon": drop_off["lon"],
            "mile": float(total_miles),
        },
    ]

    return {
        "distance_in_miles": float(total_miles),
        "duration_in_seconds": int(total_seconds),
        "geometry": geometry,
        "stops": stops,
        "daily_logs": daily_logs,
        "geocoded": {"current": cur, "pickup": pick_up, "drop_off": drop_off},
    }
