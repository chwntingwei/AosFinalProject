# global_router.py
from typing import List
from models import GeoPoint, RoutePlan
from fast_graph import FastDictGraph
from astar_utils import bounded_astar, haversine_meters

class GlobalAStarRouter:
    def find_k_nearest_nodes(self, graph: FastDictGraph, point: GeoPoint, k: int = 5) -> List[str]:
        sorted_nodes = sorted(
            graph.nodes.keys(),
            key=lambda nid: haversine_meters(point, graph.get_node_coord(nid))
        )
        return sorted_nodes[:k]

    def find_path(self, graph: FastDictGraph, origin: GeoPoint, destination: GeoPoint) -> RoutePlan:
        start_candidates = self.find_k_nearest_nodes(graph, origin, k=5)
        goal_candidates = self.find_k_nearest_nodes(graph, destination, k=5)

        for s_nid in start_candidates:
            for g_nid in goal_candidates:
                if s_nid == g_nid:
                    continue
                plan = bounded_astar(graph, s_nid, g_nid, allowed_nodes=None)
                if plan is not None and len(plan.edge_ids) > 0:
                    return plan

        raise ValueError("無法在目前載入的路網範圍內找到連通路徑，請確認起終點位於台中或台北都會區內")