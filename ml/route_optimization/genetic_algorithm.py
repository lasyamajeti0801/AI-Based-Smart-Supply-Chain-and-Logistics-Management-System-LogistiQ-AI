"""Genetic Algorithm Vehicle Routing solver with capacity and time-window penalties."""

from __future__ import annotations

import numpy as np

from ml.route_optimization.geo import (
    Waypoint,
    build_distance_matrix,
    build_travel_time_matrix,
)
from ml.route_optimization.shortest_path import (
    RouteSolution,
    VehicleRoute,
    build_vehicle_route,
    compute_route_distance,
)


def _decode_chromosome(
    chromosome: list[int],
    waypoints: list[Waypoint],
    dist_matrix: list[list[float]],
    time_matrix: list[list[int]],
    num_vehicles: int,
    vehicle_capacity: int,
) -> tuple[list[list[int]], list[int], float]:
    """Decode permutation of stop indices into capacity-feasible vehicle routes + fitness penalty."""
    routes: list[list[int]] = []
    unassigned: list[int] = []
    penalty = 0.0

    current_route = [0]
    current_load = 0
    current_time = 0

    for idx in chromosome:
        wp = waypoints[idx]
        if wp.demand_units > vehicle_capacity:
            unassigned.append(idx)
            penalty += 10000.0
            continue

        prev = current_route[-1]
        arrival = max(wp.time_window_start_min, current_time + time_matrix[prev][idx])
        feasible_load = current_load + wp.demand_units <= vehicle_capacity
        feasible_tw = arrival <= wp.time_window_end_min

        if feasible_load and (feasible_tw or len(current_route) == 1):
            current_route.append(idx)
            current_load += wp.demand_units
            current_time = arrival + wp.service_minutes
            if not feasible_tw:
                penalty += (arrival - wp.time_window_end_min) * 5.0
        else:
            current_route.append(0)
            routes.append(current_route)
            if len(routes) >= num_vehicles:
                unassigned.append(idx)
                penalty += 10000.0
                current_route = [0]
                current_load = 0
                current_time = 0
            else:
                tw_arr = max(wp.time_window_start_min, time_matrix[0][idx])
                current_route = [0, idx]
                current_load = wp.demand_units
                current_time = tw_arr + wp.service_minutes
                if tw_arr > wp.time_window_end_min:
                    penalty += (tw_arr - wp.time_window_end_min) * 5.0

    if len(current_route) > 1:
        if len(routes) < num_vehicles:
            current_route.append(0)
            routes.append(current_route)
        else:
            for idx in current_route[1:]:
                unassigned.append(idx)
                penalty += 10000.0

    total_dist = sum(compute_route_distance(r, dist_matrix) for r in routes)
    return routes, unassigned, total_dist + penalty


def _order_crossover(p1: list[int], p2: list[int], rng: np.random.Generator) -> list[int]:
    n = len(p1)
    if n < 2:
        return p1[:]
    a, b = sorted(int(v) for v in rng.choice(n, size=2, replace=False))
    child: list[int | None] = [None] * n
    child[a : b + 1] = p1[a : b + 1]
    used = set(p1[a : b + 1])
    fill = [gene for gene in p2 if gene not in used]
    pos = 0
    for i in range(n):
        if child[i] is None:
            child[i] = fill[pos]
            pos += 1
    return [int(g) for g in child]


def _mutate(chrom: list[int], rng: np.random.Generator, rate: float) -> list[int]:
    out = chrom[:]
    if len(out) >= 2 and float(rng.random()) < rate:
        i, j = sorted(int(v) for v in rng.choice(len(out), size=2, replace=False))
        if float(rng.random()) < 0.5:
            out[i], out[j] = out[j], out[i]
        else:
            out[i : j + 1] = reversed(out[i : j + 1])
    return out


def solve_genetic_routes(
    waypoints: list[Waypoint],
    *,
    num_vehicles: int = 1,
    vehicle_capacity: int = 100,
    population_size: int = 40,
    generations: int = 60,
    mutation_rate: float = 0.25,
    cost_per_km: float = 1.8,
    avg_speed_kmh: float = 45.0,
    seed: int = 42,
) -> RouteSolution:
    """Optimize VRP routes using an elitist Genetic Algorithm with Order Crossover (OX)."""
    if len(waypoints) < 2:
        raise ValueError("At least 1 depot and 1 customer stop are required.")

    rng = np.random.default_rng(seed)
    dist_matrix = build_distance_matrix(waypoints)
    time_matrix = build_travel_time_matrix(dist_matrix, avg_speed_kmh=avg_speed_kmh)

    base_stops = list(range(1, len(waypoints)))
    population: list[list[int]] = []
    # Seed initial population with a nearest-neighbor ordering + random permutations
    nn_order = sorted(base_stops, key=lambda idx: dist_matrix[0][idx])
    population.append(nn_order)
    for _ in range(population_size - 1):
        cand = base_stops[:]
        rng.shuffle(cand)
        population.append(cand)

    best_chrom = population[0]
    best_routes, best_unassigned, best_score = _decode_chromosome(
        best_chrom, waypoints, dist_matrix, time_matrix, num_vehicles, vehicle_capacity
    )

    for _ in range(generations):
        scored = []
        for chrom in population:
            r, u, s = _decode_chromosome(
                chrom, waypoints, dist_matrix, time_matrix, num_vehicles, vehicle_capacity
            )
            scored.append((s, chrom, r, u))
        scored.sort(key=lambda item: item[0])

        if scored[0][0] < best_score:
            best_score = scored[0][0]
            best_chrom = scored[0][1]
            best_routes = scored[0][2]
            best_unassigned = scored[0][3]

        elite_count = max(2, population_size // 8)
        next_pop = [item[1][:] for item in scored[:elite_count]]
        while len(next_pop) < population_size:
            k = min(4, len(scored))
            idx1 = [int(x) for x in rng.choice(len(scored), size=k, replace=False)]
            idx2 = [int(x) for x in rng.choice(len(scored), size=k, replace=False)]
            t1 = min((scored[i] for i in idx1), key=lambda x: x[0])[1]
            t2 = min((scored[i] for i in idx2), key=lambda x: x[0])[1]
            child = _order_crossover(t1, t2, rng)
            child = _mutate(child, rng, mutation_rate)
            next_pop.append(child)
        population = next_pop

    vehicle_routes: list[VehicleRoute] = [
        build_vehicle_route(v, seq, waypoints, dist_matrix, time_matrix)
        for v, seq in enumerate(best_routes)
    ]
    total_dist = round(sum(r.distance_km for r in vehicle_routes), 3)
    total_dur = sum(r.duration_min for r in vehicle_routes)

    return RouteSolution(
        algorithm="genetic_algorithm",
        routes=vehicle_routes,
        total_distance_km=total_dist,
        estimated_cost=round(total_dist * cost_per_km, 2),
        total_duration_min=total_dur,
        unassigned_stops=[waypoints[idx].id for idx in sorted(best_unassigned)],
    )
