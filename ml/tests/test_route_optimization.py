"""Tests for geospatial processing and route optimization solvers."""

import pytest

from ml.route_optimization.genetic_algorithm import solve_genetic_routes
from ml.route_optimization.geo import (
    Waypoint,
    build_distance_matrix,
    build_travel_time_matrix,
    haversine_km,
)
from ml.route_optimization.ortools_vrp import compare_routing_algorithms, solve_ortools_vrp
from ml.route_optimization.shortest_path import solve_shortest_path_routes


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


def test_shortest_path_baseline_respects_capacity() -> None:
    wps = sample_waypoints()  # total demand = 15+20+10+18 = 63
    sol_single = solve_shortest_path_routes(wps, num_vehicles=1, vehicle_capacity=100)
    assert sol_single.unassigned_stops == []
    assert len(sol_single.routes) == 1
    assert sol_single.total_distance_km > 0

    sol_split = solve_shortest_path_routes(wps, num_vehicles=2, vehicle_capacity=40)
    assert sol_split.unassigned_stops == []
    assert len(sol_split.routes) == 2
    assert all(r.total_load <= 40 for r in sol_split.routes)


def test_genetic_algorithm_vrp_converges() -> None:
    wps = sample_waypoints()
    sol = solve_genetic_routes(
        wps,
        num_vehicles=2,
        vehicle_capacity=40,
        population_size=30,
        generations=40,
    )
    assert sol.algorithm == "genetic_algorithm"
    assert sol.unassigned_stops == []
    assert all(r.total_load <= 40 for r in sol.routes)
    assert sol.total_distance_km > 0


def test_ortools_cvrp_and_algorithm_comparison() -> None:
    wps = sample_waypoints()
    sol = solve_ortools_vrp(wps, num_vehicles=2, vehicle_capacity=40)
    assert sol.algorithm == "ortools_cvrp"
    assert sol.unassigned_stops == []
    assert all(r.total_load <= 40 for r in sol.routes)

    comparison = compare_routing_algorithms(wps, num_vehicles=2, vehicle_capacity=40)
    assert comparison["best_algorithm"] in {"shortest_path_2opt", "genetic_algorithm", "ortools_cvrp"}
    assert len(comparison["solutions"]) == 3



