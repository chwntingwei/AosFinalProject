# core/safety_filter.py
from models import VehicleState, RoutePlan, RerouteDecision
from fast_graph import FastDictGraph

class SafetyAndHysteresisFilter:
    def __init__(self, graph: FastDictGraph, min_time_saved_sec: float = 90.0, 
                 min_saved_ratio: float = 0.15, min_reaction_meters: float = 150.0, reaction_sec: float = 6.0):
        self.graph = graph
        self.min_time_saved_sec = min_time_saved_sec
        self.min_saved_ratio = min_saved_ratio
        self.min_reaction_meters = min_reaction_meters
        self.reaction_sec = reaction_sec

    def evaluate(self, vehicle: VehicleState, old_route: RoutePlan, new_route: RoutePlan) -> RerouteDecision:
        # 計算舊路線從當前位置算起的剩餘最新時間
        old_rem_time = new_route.estimated_time_sec if old_route.node_ids == new_route.node_ids else self._calc_remaining_time(old_route, new_route.node_ids[0])
        
        if old_route.node_ids == new_route.node_ids:
            return RerouteDecision(False, new_route, 0.0, "NO_BETTER_PATH_FOUND", 0.0)

        time_saved = old_rem_time - new_route.estimated_time_sec
        saved_ratio = time_saved / max(old_rem_time, 1.0)

        # 閘門 1：遲滯門檻 (Hysteresis) 防止路線震盪
        if time_saved < self.min_time_saved_sec or saved_ratio < self.min_saved_ratio:
            kept_route = self._slice_old_route(old_route, new_route.node_ids[0], old_rem_time)
            return RerouteDecision(False, kept_route, time_saved, "BELOW_HYSTERESIS_THRESHOLD", 0.0)

        # 閘門 2：安全反應距離鎖定 (Safety Lock-out Zone)
        dist_to_split = self._distance_to_divergence(old_route, new_route)
        required_safe_dist = max(self.min_reaction_meters, vehicle.speed_mps * self.reaction_sec)
        
        if dist_to_split < required_safe_dist:
            kept_route = self._slice_old_route(old_route, new_route.node_ids[0], old_rem_time)
            return RerouteDecision(False, kept_route, time_saved, "LOCKED_BY_SAFETY_DISTANCE", 0.0)

        return RerouteDecision(True, new_route, time_saved, "LOCAL_OPT_REROUTED", 0.0)

    def _distance_to_divergence(self, old_route: RoutePlan, new_route: RoutePlan) -> float:
        # 對齊起點後，計算距離第一個分歧路口的公尺數
        start_nid = new_route.node_ids[0]
        try:
            idx = old_route.node_ids.index(start_nid)
        except ValueError:
            return 0.0
            
        old_sub_nodes = old_route.node_ids[idx:]
        old_sub_edges = old_route.edge_ids[idx:]
        
        dist = 0.0
        for i in range(min(len(old_sub_nodes), len(new_route.node_ids)) - 1):
            if old_sub_nodes[i+1] != new_route.node_ids[i+1]:
                break
            dist += self.graph.edges[old_sub_edges[i]]["length_m"]
        return dist

    def _calc_remaining_time(self, old_route: RoutePlan, start_nid: str) -> float:
        try:
            idx = old_route.node_ids.index(start_nid)
            return sum(self.graph.get_edge_weight(eid) for eid in old_route.edge_ids[idx:])
        except ValueError:
            return old_route.estimated_time_sec

    def _slice_old_route(self, old_route: RoutePlan, start_nid: str, rem_time: float) -> RoutePlan:
        try:
            idx = old_route.node_ids.index(start_nid)
            return RoutePlan(old_route.node_ids[idx:], old_route.edge_ids[idx:], old_route.coordinates[idx:], rem_time)
        except ValueError:
            return old_route