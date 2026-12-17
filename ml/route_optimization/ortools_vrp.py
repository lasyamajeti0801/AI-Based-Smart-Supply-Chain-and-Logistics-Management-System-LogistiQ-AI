"""Capacitated Vehicle Routing with Time Windows (CVRPTW) solver using Google OR-Tools."""

from __future__ import annotations

from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from ml.route_optimization.genetic_algorithm import solve_genetic_routes
from ml.route_optimization.geo import (
    Waypoint,
    build_distance_matrix,
    build_travel_time_matrix,
)
from ml.route_optimization.shortest_path import (
    RouteSolution,
    VehicleRoute,
    build_vehicle_route,
    solve_shortest_path_routes,
)


def solve_ortools_vrp(
    waypoints: list[Waypoint],
    *,
    num_vehicles: int = 1,
    vehicle_capacity: int = 100,
    cost_per_km: float = 1.8,
    avg_speed_kmh: float = 45.0,
    time_limit_seconds: int = 3,
) -> RouteSolution:
    """Solve CVRPTW using Google OR-Tools RoutingModel."""
    if len(waypoints) < 2:
        raise ValueError("At least 1 depot and 1 customer stop are required.")
    if num_vehicles < 1 or vehicle_capacity <= 0:
        raise ValueError("num_vehicles and vehicle_capacity must be positive.")

    dist_matrix = build_distance_matrix(waypoints)
    time_matrix = build_travel_time_matrix(dist_matrix, avg_speed_kmh=avg_speed_kmh)
    # OR-Tools expects integer arc weights -> scale km to meters
    meter_matrix = [[round(d * 1000.0) for d in row] for row in dist_matrix]

    manager = pywrapcp.RoutingIndexManager(len(waypoints), num_vehicles, 0)
    routing = pywrapcp.RoutingModel(manager)

    def distance_callback(from_index: int, to_index: int) -> int:
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return meter_matrix[from_node][to_node]

    transit_idx = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_idx)

    # Capacity dimension
    demands = [max(0, wp.demand_units) for wp in waypoints]

    def demand_callback(from_index: int) -> int:
        return demands[manager.IndexToNode(from_index)]

    demand_idx = routing.RegisterUnaryTransitCallback(demand_callback)
    routing.AddDimensionWithVehicleCapacity(
        demand_idx,
        0,
        [vehicle_capacity] * num_vehicles,
        True,
        "Capacity",
    )

    # Time window + service duration dimension
    def time_callback(from_index: int, to_index: int) -> int:
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        svc = waypoints[from_node].service_minutes if from_node != 0 else 0
        return svc + time_matrix[from_node][to_node]

    time_idx = routing.RegisterTransitCallback(time_callback)
    routing.AddDimension(
        time_idx,
        60,  # max waiting slack (min)
        1440,
        False,
        "Time",
    )
    time_dimension = routing.GetDimensionOrDie("Time")
    for loc_idx, wp in enumerate(waypoints):
        if loc_idx == 0:
            continue
        index = manager.NodeToIndex(loc_idx)
        time_dimension.CumulVar(index).SetRange(wp.time_window_start_min, wp.time_window_end_min)

    for v in range(num_vehicles):
        routing.AddVariableMinimizedByFinalizer(time_dimension.CumulVar(routing.Start(v)))
        routing.AddVariableMinimizedByFinalizer(time_dimension.CumulVar(routing.End(v)))

    # Allow dropping impossible nodes only under high penalty
    for node in range(1, len(waypoints)):
        routing.AddDisjunction([manager.NodeToIndex(node)], 1_000_000)

    search_params = pywrapcp.DefaultRoutingSearchParameters()
    search_params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    search_params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    search_params.time_limit.seconds = time_limit_seconds

    solution = routing.SolveWithParameters(search_params)
    if solution is None:
        return solve_shortest_path_routes(
            waypoints,
            num_vehicles=num_vehicles,
            vehicle_capacity=vehicle_capacity,
            cost_per_km=cost_per_km,
            avg_speed_kmh=avg_speed_kmh,
        )

    routes: list[VehicleRoute] = []
    visited: set[int] = set()
    for v in range(num_vehicles):
        idx = routing.Start(v)
        seq: list[int] = []
        while not routing.IsEnd(idx):
            node = manager.IndexToNode(idx)
            seq.append(node)
            if node != 0:
                visited.add(node)
            idx = solution.Value(routing.NextVar(idx))
        seq.append(manager.IndexToNode(idx))
        if len(seq) > 2:
            routes.append(build_vehicle_route(v, seq, waypoints, dist_matrix, time_matrix))

    unassigned = [waypoints[i].id for i in range(1, len(waypoints)) if i not in visited]
    total_dist = round(sum(r.distance_km for r in routes), 3)
    total_dur = sum(r.duration_min for r in routes)
    return RouteSolution(
        algorithm="ortools_cvrp",
        routes=routes,
        total_distance_km=total_dist,
        estimated_cost=round(total_dist * cost_per_km, 2),
        total_duration_min=total_dur,
        unassigned_stops=unassigned,
    )


def compare_routing_algorithms(
    waypoints: list[Waypoint],
    *,
    num_vehicles: int = 1,
    vehicle_capacity: int = 100,
    cost_per_km: float = 1.8,
) -> dict[str, object]:
    """Run shortest-path baseline, Genetic Algorithm, and OR-Tools solvers and compare."""
    baseline = solve_shortest_path_routes(
        waypoints,
        num_vehicles=num_vehicles,
        vehicle_capacity=vehicle_capacity,
        cost_per_km=cost_per_km,
    )
    ga = solve_genetic_routes(
        waypoints,
        num_vehicles=num_vehicles,
        vehicle_capacity=vehicle_capacity,
        cost_per_km=cost_per_km,
    )
    ortools_sol = solve_ortools_vrp(
        waypoints,
        num_vehicles=num_vehicles,
        vehicle_capacity=vehicle_capacity,
        cost_per_km=cost_per_km,
    )

    candidates = [baseline, ga, ortools_sol]
    feasible = [c for c in candidates if not c.unassigned_stops]
    best = min(feasible or candidates, key=lambda c: c.total_distance_km)

    def _savings_pct(dist: float) -> float:
        if baseline.total_distance_km <= 0:
            return 0.0
        return round(((baseline.total_distance_km - dist) / baseline.total_distance_km) * 100.0, 2)

    return {
        "best_algorithm": best.algorithm,
        "solutions": [
            {
                "algorithm": sol.algorithm,
                "total_distance_km": sol.total_distance_km,
                "estimated_cost": sol.estimated_cost,
                "total_duration_min": sol.total_duration_min,
                "unassigned_stops": sol.unassigned_stops,
                "savings_vs_baseline_pct": _savings_pct(sol.total_distance_km),
                "routes": [
                    {
                        "vehicle_index": r.vehicle_index,
                        "stop_ids": r.stop_ids,
                        "coordinates": r.coordinates,
                        "total_load": r.total_load,
                        "distance_km": r.distance_km,
                        "duration_min": r.duration_min,
                    }
                    for r in sol.routes
                ],
            }
            for sol in candidates
        ],
    }
