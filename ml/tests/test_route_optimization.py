"""Tests for geospatial processing and route optimization solvers."""

import pytest

from ml.route_optimization.geo import (
    Waypoint,
    build_distance_matrix,
    build_travel_time_matrix,
    haversine_km,
)


def sample_waypoints() -> list[Waypoint]:
    return [
        Waypoint(id="DEPOT", name="Central Hub", lat=30.2672, lng=-97.7431, demand_units=0),
        Waypoint(id="S1", name="Stop North", lat=30.3900, lng=-97.7200, demand_units=15),
        Waypoint(id="S2", name="Stop East", lat=30.2800, lng=-97.6200, demand_units=20),
        Waypoint(id="S3", name="Stop South", lat=30.1800, lng=-97.7900, demand_units=10),
        Waypoint(id="S4", name="Stop West", lat=30.3100, lng=-97.8600, demand_units=18),
    ]


def test_haversine_and_matrices() -> None:
    d_zero = haversine_km(30.2672, -97.7431, 30.2672, -97.7431)
    assert d_zero == 0.0

    # Austin to Dallas is roughly 293 km straight-line
    d_atx_dal = haversine_km(30.2672, -97.7431, 32.7767, -96.7970)
    assert 285.0 <= d_atx_dal <= 305.0

    with pytest.raises(ValueError):
        haversine_km(95.0, 0.0, 0.0, 0.0)

    wps = sample_waypoints()
    dist_mat = build_distance_matrix(wps)
    assert len(dist_mat) == len(wps)
    assert dist_mat[0][0] == 0.0
    assert dist_mat[0][1] == dist_mat[1][0] > 0.0

    time_mat = build_travel_time_matrix(dist_mat, avg_speed_kmh=50.0)
    assert time_mat[0][1] > 0
