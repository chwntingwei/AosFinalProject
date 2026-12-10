# benchmark.py
import time
from models import GeoPoint, VehicleState
from fast_graph import FastDictGraph
from traffic_provider import MockTrafficProvider
from cost_model import DynamicCostModel
from global_router import GlobalAStarRouter
from local_optimizer import LocalWindowOptimizer
from safety_filter import SafetyAndHysteresisFilter
from navigation_engine import NavigationEngine

def create_grid_graph(rows: int = 40, cols: int = 40) -> FastDictGraph:
    g = FastDictGraph()
    base_lat, base_lon = 25.0330, 121.5654  # 台北 101 附近基準點
    step = 0.002  # 每格約 200 公尺
    for r in range(rows):
        for c in range(cols):
            g.add_node(f"{r}_{c}", base_lat + r * step, base_lon + c * step)
    for r in range(rows):
        for c in range(cols):
            if r + 1 < rows:
                g.add_edge(f"E_{r}_{c}_N", f"{r}_{c}", f"{r+1}_{c}", length_m=200.0)
            if c + 1 < cols:
                g.add_edge(f"E_{r}_{c}_E", f"{r}_{c}", f"{r}_{c+1}", length_m=200.0)
    return g

if __name__ == "__main__":
    print("=== TaipeiFlow 演算法模組啟動測試 ===")
    # 1. 組裝所有解耦組件 (Dependency Injection)
    graph = create_grid_graph(40, 40)
    traffic = MockTrafficProvider()
    cost_model = DynamicCostModel()
    global_router = GlobalAStarRouter()
    local_opt = LocalWindowOptimizer(lookahead_meters=1500.0)
    safety_filter = SafetyAndHysteresisFilter(graph, min_time_saved_sec=60.0)

    engine = NavigationEngine(graph, traffic, cost_model, global_router, local_opt, safety_filter)

    # 2. 初始出發規劃 (0_0 -> 35_35)
    origin = GeoPoint(25.0330, 121.5654)
    dest = GeoPoint(25.0330 + 35 * 0.002, 121.5654 + 35 * 0.002)
    
    t_g0 = time.perf_counter()
    route = engine.start_navigation(origin, dest)
    global_ms = (time.perf_counter() - t_g0) * 1000
    print(f"[初始規劃 Global A*] 節點數: {len(route.node_ids)} | 預估時間: {route.estimated_time_sec:.1f} 秒 | 耗時: {global_ms:.3f} ms")

    # 3. 模擬車輛行駛到第 3 個節點，前方突然發生大塞車 (車速降至 1.2 m/s)
    curr_node = route.node_ids[2]
    blocked_edge = route.edge_ids[4]  # 距離前方兩個路口處塞車 (超過 150m 安全距離)
    traffic.inject_congestion(blocked_edge, speed_mps=1.2)

    vehicle = VehicleState(
        position=graph.get_node_coord(curr_node),
        speed_mps=13.89,
        heading=45.0,
        current_edge_id=route.edge_ids[2]
    )

    decision = engine.on_periodic_tick(vehicle)
    print(f"[局部重算 Local Opt] 是否改道: {decision.is_rerouted} | 決策原因: {decision.reason}")
    print(f"[效能對比數據] 省下時間: {decision.time_saved_sec:.1f} 秒 | Local Opt 耗時: {decision.compute_time_ms:.3f} ms (vs Global {global_ms:.3f} ms)")