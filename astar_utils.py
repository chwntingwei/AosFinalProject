# core/astar_utils.py
import heapq
import math
from typing import Dict, List, Optional, Set, Tuple
from models import GeoPoint, RoutePlan
from fast_graph import FastDictGraph

def haversine_meters(p1: GeoPoint, p2: GeoPoint) -> float:
    R = 6371000.0
    phi1, phi2 = math.radians(p1.lat), math.radians(p2.lat)
    dphi = math.radians(p2.lat - p1.lat)
    dlambda = math.radians(p2.lon - p1.lon)
    a = math.sin(dphi / 2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2)**2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def bounded_astar(
    graph: FastDictGraph,
    start_node: str,
    goal_node: str,
    allowed_nodes: Optional[Set[str]] = None,
    max_speed_mps: float = 22.22  # 80 km/h 作為可採納啟發式上限
) -> Optional[RoutePlan]:
    goal_pt = graph.get_node_coord(goal_node)
    
    open_heap: List[Tuple[float, str]] = []
    heapq.heappush(open_heap, (0.0, start_node))
    
    came_from: Dict[str, str] = {}
    g_score: Dict[str, float] = {start_node: 0.0}
    
    while open_heap:
        _, current = heapq.heappop(open_heap)
        
        if current == goal_node:
            return _reconstruct_path(graph, came_from, current, g_score[goal_node])
            
        for neighbor in graph.get_neighbors(current):
            # Local Opt 空間剪枝：超出局部視窗的節點直接跳過
            if allowed_nodes is not None and neighbor not in allowed_nodes:
                continue
                
            edge_id = graph.get_edge_id(current, neighbor)
            tentative_g = g_score[current] + graph.get_edge_weight(edge_id)
            
            if tentative_g < g_score.get(neighbor, float("inf")):
                came_from[neighbor] = current
                g_score[neighbor] = tentative_g
                h = haversine_meters(graph.get_node_coord(neighbor), goal_pt) / max_speed_mps
                heapq.heappush(open_heap, (tentative_g + h, neighbor))
                
    return None

def _reconstruct_path(graph: FastDictGraph, came_from: Dict[str, str], current: str, total_time: float) -> RoutePlan:
    node_ids = [current]
    while current in came_from:
        current = came_from[current]
        node_ids.append(current)
    node_ids.reverse()
    
    edge_ids = [graph.get_edge_id(node_ids[i], node_ids[i+1]) for i in range(len(node_ids) - 1)]
    coords = [graph.get_node_coord(nid) for nid in node_ids]
    return RoutePlan(node_ids=node_ids, edge_ids=edge_ids, coordinates=coords, estimated_time_sec=total_time)