"""Distance and delivery-time calculations for Twiggy Genie."""
from __future__ import annotations

import math

EARTH_RADIUS_KM = 6371.0088
AVERAGE_DELIVERY_SPEED_KMPH = 20.0


def haversine_km(
    origin_lat: float,
    origin_lng: float,
    destination_lat: float,
    destination_lng: float,
) -> float:
    """Return great-circle distance between two latitude/longitude points."""
    values = (origin_lat, origin_lng, destination_lat, destination_lng)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("Coordinates must be finite numbers.")
    if not (-90 <= origin_lat <= 90 and -90 <= destination_lat <= 90):
        raise ValueError("Latitude must be between -90 and 90.")
    if not (-180 <= origin_lng <= 180 and -180 <= destination_lng <= 180):
        raise ValueError("Longitude must be between -180 and 180.")

    lat1 = math.radians(origin_lat)
    lat2 = math.radians(destination_lat)
    delta_lat = math.radians(destination_lat - origin_lat)
    delta_lng = math.radians(destination_lng - origin_lng)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(delta_lng / 2) ** 2
    )
    central_angle = 2 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1 - a)))
    return EARTH_RADIUS_KM * central_angle


def travel_minutes(distance_km: float) -> int:
    """Estimate travel time using a deterministic average delivery speed."""
    if distance_km < 0 or not math.isfinite(distance_km):
        raise ValueError("Distance must be a finite, non-negative number.")
    # At least one minute so that a zero-distance estimate remains meaningful.
    return max(1, math.ceil((distance_km / AVERAGE_DELIVERY_SPEED_KMPH) * 60))


def delivery_eta_minutes(prep_minutes: int, distance_km: float) -> int:
    """Competition ETA contract: preparation time + distance-based travel time."""
    if prep_minutes <= 0:
        raise ValueError("Preparation time must be positive.")
    return prep_minutes + travel_minutes(distance_km)
