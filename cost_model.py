# core/cost_model.py
from typing import Dict, Set
from fast_graph import FastDictGraph

class RoutingMode:
    FASTEST = "fastest"       # 即時動態最快時間
    SCOOTER = "scooter"       # 機車模式（避開高架與快速道路）
    SHORTEST = "shortest"     # 最短距離優先

class DynamicCostModel:
    def __init__(self, min_speed_mps: float = 1.0, incident_penalty_sec: float = 600.0):
        self.min_speed_mps = min_speed_mps  # 防止除以零（極度壅塞最低算 3.6 km/h）
        self.incident_penalty_sec = incident_penalty_sec
        self.active_incidents: Set[str] = set()

    def set_incidents(self, incident_edge_ids: Set[str]) -> None:
        self.active_incidents = incident_edge_ids

    def apply_updates(self, graph: FastDictGraph, realtime_speeds: Dict[str, float]) -> None:
        if not realtime_speeds:
            return
        """批次更新有變動的路段權重，未更新路段維持原速限或上次狀態"""
        for edge_id, speed_mps in realtime_speeds.items():
            if edge_id not in graph.edges:
                continue
            edge_data = graph.edges[edge_id]
            effective_speed = max(speed_mps, self.min_speed_mps)
            travel_time = edge_data["length_m"] / effective_speed
            
            if edge_id in self.active_incidents:
                travel_time += self.incident_penalty_sec
                
            graph.update_edge_weight(edge_id, travel_time)