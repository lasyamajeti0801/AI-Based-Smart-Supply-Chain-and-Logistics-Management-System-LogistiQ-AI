"""Geographic coordinate validation, Haversine distance, and travel-time matrix processing."""

from __future__ import annotations

import math
from dataclasses import dataclass

EARTH_RADIUS_KM = 6371.0088


@dataclass(frozen=True)
class Waypoint:
    id: str
    name: str
    lat: float
    lng: float
    demand_units: int = 0
    service_minutes: int = 10
    time_window_start_min: int = 0
    time_window_end_min: int = 1440


def validate_coordinates(lat: float, lng: float) -> None:
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        raise ValueError(f"Invalid coordinates ({lat}, {lng}). Latitude must be [-90,90], longitude [-180,180].")


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two WGS-84 coordinates in kilometers."""
    validate_coordinates(lat1, lng1)
    validate_coordinates(lat2, lng2)

    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)

    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_KM * math.asin(math.sqrt(min(1.0, a)))


def build_distance_matrix(
    waypoints: list[Waypoint],
    *,
    road_circuity_factor: float = 1.25,
) -> list[list[float]]:
    """Build symmetric road-adjusted kilometer matrix across waypoints."""
    if not waypoints:
        raise ValueError("waypoints must not be empty.")
    n = len(waypoints)
    matrix = [[0.0] * n for _ in range(n)]
    for i in range(n):
        validate_coordinates(waypoints[i].lat, waypoints[i].lng)
        for j in range(i + 1, n):
            dist = round(
                haversine_km(waypoints[i].lat, waypoints[i].lng, waypoints[j].lat, waypoints[j].lng)
                * road_circuity_factor,
                3,
            )
            matrix[i][j] = dist
            matrix[j][i] = dist
    return matrix


def build_travel_time_matrix(
    distance_matrix: list[list[float]],
    *,
    avg_speed_kmh: float = 45.0,
) -> list[list[int]]:
    """Convert distance matrix (km) to integer travel minutes."""
    if avg_speed_kmh <= 0:
        raise ValueError("avg_speed_kmh must be positive.")
    return [
        [0 if i == j else max(1, round((dist / avg_speed_kmh) * 60.0)) for j, dist in enumerate(row)]
        for i, row in enumerate(distance_matrix)
    ]
