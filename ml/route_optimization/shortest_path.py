"""Shortest-path baseline (Nearest-Neighbor + 2-opt local refinement) for delivery routing."""

from __future__ import annotations

from dataclasses import dataclass

from ml.route_optimization.geo import (
    Waypoint,
    build_distance_matrix,
    build_travel_time_matrix,
)


@dataclass
class VehicleRoute:
    vehicle_index: int
    stop_indices: list[int]
    stop_ids: list[str]
    coordinates: list[list[float]]
    total_load: int
    distance_km: float
    duration_min: int


@dataclass
class RouteSolution:
    algorithm: str
    routes: list[VehicleRoute]
    total_distance_km: float
    estimated_cost: float
    total_duration_min: int
    unassigned_stops: list[str]


def compute_route_distance(indices: list[int], dist_matrix: list[list[float]]) -> float:
    if len(indices) < 2:
        return 0.0
    return round(sum(dist_matrix[indices[i]][indices[i + 1]] for i in range(len(indices) - 1)), 3)


def two_opt_refine(route: list[int], dist_matrix: list[list[float]]) -> list[int]:
    """Apply 2-opt edge swaps on a depot-to-depot route [0, ..., 0]."""
    if len(route) <= 4:
        return route
    best = route[:]
    improved = True
    while improved:
        improved = False
        best_dist = compute_route_distance(best, dist_matrix)
        for i in range(1, len(best) - 2):
            for j in range(i + 1, len(best) - 1):
                candidate = best[:i] + best[i : j + 1][::-1] + best[j + 1 :]
                cand_dist = compute_route_distance(candidate, dist_matrix)
                if cand_dist + 1e-6 < best_dist:
                    best = candidate
                    best_dist = cand_dist
                    improved = True
    return best


def build_vehicle_route(
    vehicle_index: int,
    indices: list[int],
    waypoints: list[Waypoint],
    dist_matrix: list[list[float]],
    time_matrix: list[list[int]],
) -> VehicleRoute:
    dist_km = compute_route_distance(indices, dist_matrix)
    travel_min = sum(time_matrix[indices[k]][indices[k + 1]] for k in range(len(indices) - 1))
    service_min = sum(waypoints[idx].service_minutes for idx in indices[1:-1])
    total_load = sum(waypoints[idx].demand_units for idx in indices[1:-1])
    return VehicleRoute(
        vehicle_index=vehicle_index,
        stop_indices=indices,
        stop_ids=[waypoints[idx].id for idx in indices],
        coordinates=[[waypoints[idx].lat, waypoints[idx].lng] for idx in indices],
        total_load=total_load,
        distance_km=dist_km,
        duration_min=travel_min + service_min,
    )


def solve_shortest_path_routes(
    waypoints: list[Waypoint],
    *,
    num_vehicles: int = 1,
    vehicle_capacity: int = 100,
    cost_per_km: float = 1.8,
    avg_speed_kmh: float = 45.0,
) -> RouteSolution:
    """Partition stops across vehicles via Nearest-Neighbor and refine each route with 2-opt."""
    if len(waypoints) < 2:
        raise ValueError("At least 1 depot and 1 customer stop are required.")
    if num_vehicles < 1 or vehicle_capacity <= 0:
        raise ValueError("num_vehicles and vehicle_capacity must be positive.")

    dist_matrix = build_distance_matrix(waypoints)
    time_matrix = build_travel_time_matrix(dist_matrix, avg_speed_kmh=avg_speed_kmh)

    unvisited = set(range(1, len(waypoints)))
    routes: list[VehicleRoute] = []

    for v in range(num_vehicles):
        if not unvisited:
            break
        seq = [0]
        load = 0
        curr = 0
        while unvisited:
            feasible = [idx for idx in unvisited if load + waypoints[idx].demand_units <= vehicle_capacity]
            if not feasible:
                break
            nxt = min(feasible, key=lambda idx: dist_matrix[curr][idx])
            seq.append(nxt)
            load += waypoints[nxt].demand_units
            unvisited.remove(nxt)
            curr = nxt
        if len(seq) > 1:
            seq.append(0)
            seq = two_opt_refine(seq, dist_matrix)
            routes.append(build_vehicle_route(v, seq, waypoints, dist_matrix, time_matrix))

    total_dist = round(sum(r.distance_km for r in routes), 3)
    total_dur = sum(r.duration_min for r in routes)
    return RouteSolution(
        algorithm="shortest_path_2opt",
        routes=routes,
        total_distance_km=total_dist,
        estimated_cost=round(total_dist * cost_per_km, 2),
        total_duration_min=total_dur,
        unassigned_stops=[waypoints[idx].id for idx in sorted(unvisited)],
    )
