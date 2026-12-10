# core/local_optimizer.py
from typing import Optional
from models import VehicleState, RoutePlan
from fast_graph import FastDictGraph
from astar_utils import bounded_astar, haversine_meters

class LocalWindowOptimizer:
    def __init__(self, lookahead_meters: float = 3000.0, bbox_padding_deg: float = 0.015, trigger_ratio: float = 1.2):
        self.lookahead_meters = lookahead_meters    # 往前看 3 公里
        self.bbox_padding_deg = bbox_padding_deg    # 局部搜尋矩形外擴約 1.5 公里
        self.trigger_ratio = trigger_ratio          # 局部路段時間惡化超過 20% 才重算

    def optimize(self, graph: FastDictGraph, current_route: RoutePlan, vehicle: VehicleState) -> RoutePlan:
        # 1. 定位車輛目前在原路徑上的哪個節點索引
        curr_idx = self._locate_current_index(graph, current_route, vehicle)
        if curr_idx >= len(current_route.node_ids) - 2:
            return current_route  # 快到終點了，不重算

        # 2. 切出前方 lookahead_meters 的局部視窗，找出匯回點 (Merge Node)
        merge_idx = curr_idx + 1
        acc_dist = 0.0
        while merge_idx < len(current_route.node_ids) - 1:
            eid = current_route.edge_ids[merge_idx - 1]
            acc_dist += graph.edges[eid]["length_m"]
            if acc_dist >= self.lookahead_meters:
                break
            merge_idx += 1

        # 3. 計算這段局部視窗「在最新路況下」的實際耗時
        window_edges = current_route.edge_ids[curr_idx:merge_idx]
        updated_window_time = sum(graph.get_edge_weight(eid) for eid in window_edges)
        
        # 計算這段局部視窗「原始速限下」的基準耗時
        baseline_window_time = sum(
            graph.edges[eid]["length_m"] / graph.edges[eid]["speed_limit_mps"]
            for eid in window_edges
        )

        # Early Exit：前方視窗沒塞車，直接省掉搜尋運算！
        if updated_window_time <= baseline_window_time * self.trigger_ratio:
            return self._refresh_route_total_time(graph, current_route, curr_idx)

        # 4. 劃定局部 Bounding Box 子圖並執行 Bounded A*
        start_nid = current_route.node_ids[curr_idx]
        merge_nid = current_route.node_ids[merge_idx]
        p_start, p_merge = graph.get_node_coord(start_nid), graph.get_node_coord(merge_nid)
        
        bbox = (
            min(p_start.lat, p_merge.lat) - self.bbox_padding_deg,
            max(p_start.lat, p_merge.lat) + self.bbox_padding_deg,
            min(p_start.lon, p_merge.lon) - self.bbox_padding_deg,
            max(p_start.lon, p_merge.lon) + self.bbox_padding_deg,
        )
        local_subgraph_nodes = graph.get_subgraph_nodes(bbox)
        
        detour_plan = bounded_astar(graph, start_nid, merge_nid, allowed_nodes=local_subgraph_nodes)
        if detour_plan is None:
            return self._refresh_route_total_time(graph, current_route, curr_idx)

        # 5. 拼接路徑：[已走過/當前節點] + [局部繞道路段] + [匯回點之後的剩餘原路徑]
        tail_nodes = current_route.node_ids[merge_idx + 1:]
        new_nodes = detour_plan.node_ids + tail_nodes
        new_edges = [graph.get_edge_id(new_nodes[i], new_nodes[i+1]) for i in range(len(new_nodes) - 1)]
        new_coords = [graph.get_node_coord(nid) for nid in new_nodes]
        new_total_time = sum(graph.get_edge_weight(eid) for eid in new_edges)

        return RoutePlan(
            node_ids=new_nodes,
            edge_ids=new_edges,
            coordinates=new_coords,
            estimated_time_sec=new_total_time
        )

    def _locate_current_index(self, graph: FastDictGraph, route: RoutePlan, vehicle: VehicleState) -> int:
        # 尋找距離車輛最近的剩餘路徑節點
        best_idx = 0
        min_dist = float("inf")
        for i, pt in enumerate(route.coordinates):
            d = haversine_meters(vehicle.position, pt)
            if d < min_dist:
                min_dist = d
                best_idx = i
        return best_idx

    def _refresh_route_total_time(self, graph: FastDictGraph, route: RoutePlan, curr_idx: int) -> RoutePlan:
        rem_nodes = route.node_ids[curr_idx:]
        rem_edges = route.edge_ids[curr_idx:]
        rem_coords = route.coordinates[curr_idx:]
        total_time = sum(graph.get_edge_weight(eid) for eid in rem_edges)
        return RoutePlan(node_ids=rem_nodes, edge_ids=rem_edges, coordinates=rem_coords, estimated_time_sec=total_time)