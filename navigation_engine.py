import time
from typing import Optional
from models import VehicleState, GeoPoint, RoutePlan, RerouteDecision
from interfaces import RoadGraphProtocol, TrafficProviderProtocol

class NavigationEngine:
    def __init__(self, graph: RoadGraphProtocol, traffic_provider: TrafficProviderProtocol, 
                 cost_model, global_router, local_optimizer, safety_filter):
        self.graph = graph
        self.traffic = traffic_provider
        self.cost_model = cost_model
        self.global_router = global_router
        self.local_optimizer = local_optimizer
        self.safety_filter = safety_filter
        self.current_route: Optional[RoutePlan] = None

    def start_navigation(self, origin: GeoPoint, destination: GeoPoint) -> RoutePlan:
        self._sync_traffic_weights()
        self.current_route = self.global_router.find_path(self.graph, origin, destination)
        return self.current_route

    def on_periodic_tick(self, vehicle: VehicleState) -> RerouteDecision:
        t0 = time.perf_counter()
        self._sync_traffic_weights()

        candidate_route = self.local_optimizer.optimize(
            graph=self.graph,
            current_route=self.current_route,
            vehicle=vehicle
        )

        decision = self.safety_filter.evaluate(
            vehicle=vehicle,
            old_route=self.current_route,
            new_route=candidate_route
        )

        if decision.is_rerouted:
            self.current_route = decision.active_route

        decision.compute_time_ms = (time.perf_counter() - t0) * 1000
        return decision

    def _sync_traffic_weights(self):
        speeds = self.traffic.fetch_realtime_speeds()
        self.cost_model.apply_updates(self.graph, speeds)