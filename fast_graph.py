# infrastructure/fast_graph.py
import math
from typing import Dict, List, Tuple
from models import GeoPoint
from interfaces import RoadGraphProtocol

class FastDictGraph(RoadGraphProtocol):
    """純 Python 字典實作的高速圖結構，查詢時間複雜度 O(1)"""
    def __init__(self):
        self.nodes: Dict[str, GeoPoint] = {}
        # adj[u] = [(v, edge_id), ...]
        self.adj: Dict[str, List[Tuple[str, str]]] = {}
        # edges[edge_id] = {"u": str, "v": str, "length_m": float, "speed_limit_mps": float, "weight": float}
        self.edges: Dict[str, dict] = {}

    def add_node(self, node_id: str, lat: float, lon: float) -> None:
        self.nodes[node_id] = GeoPoint(lat=lat, lon=lon)
        if node_id not in self.adj:
            self.adj[node_id] = []

    def add_edge(self, edge_id: str, u: str, v: str, length_m: float, speed_limit_mps: float = 13.89) -> None:
        # 預設速限 50 km/h ≈ 13.89 m/s
        initial_weight = length_m / speed_limit_mps
        self.edges[edge_id] = {
            "u": u,
            "v": v,
            "length_m": length_m,
            "speed_limit_mps": speed_limit_mps,
            "weight": initial_weight
        }
        self.adj.setdefault(u, []).append((v, edge_id))

    def get_neighbors(self, node_id: str) -> List[str]:
        return [v for v, _ in self.adj.get(node_id, [])]

    def get_edge_id(self, u: str, v: str) -> str:
        for neighbor, eid in self.adj.get(u, []):
            if neighbor == v:
                return eid
        raise KeyError(f"Edge not found between {u} and {v}")

    def get_edge_weight(self, edge_id: str) -> float:
        return self.edges[edge_id]["weight"]

    def update_edge_weight(self, edge_id: str, new_weight: float) -> None:
        if edge_id in self.edges:
            self.edges[edge_id]["weight"] = new_weight

    def get_node_coord(self, node_id: str) -> GeoPoint:
        return self.nodes[node_id]

    def get_subgraph_nodes(self, bbox: tuple) -> set:
        min_lat, max_lat, min_lon, max_lon = bbox
        return {
            nid for nid, pt in self.nodes.items()
            if min_lat <= pt.lat <= max_lat and min_lon <= pt.lon <= max_lon
        }