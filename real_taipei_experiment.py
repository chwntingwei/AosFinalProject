# real_taipei_experiment.py
import pickle
import time
from models import GeoPoint, VehicleState
from traffic_provider import MockTrafficProvider
from cost_model import DynamicCostModel
from global_router import GlobalAStarRouter
from local_optimizer import LocalWindowOptimizer
from safety_filter import SafetyAndHysteresisFilter
from navigation_engine import NavigationEngine

if __name__ == "__main__":
    t_load0 = time.perf_counter()
    with open("taipei_graph.pkl", "rb") as f:
        graph = pickle.load(f)
    load_ms = (time.perf_counter() - t_load0) * 1000
    print(f"=== 載入真實台北市路網 ({len(graph.nodes)} 路口, {len(graph.edges)} 路段) 耗時: {load_ms:.1f} ms ===")

    traffic = MockTrafficProvider()
    cost_model = DynamicCostModel()
    global_router = GlobalAStarRouter()
    local_opt = LocalWindowOptimizer(lookahead_meters=3000.0, bbox_padding_deg=0.015)
    safety_filter = SafetyAndHysteresisFilter(graph, min_time_saved_sec=60.0, min_saved_ratio=0.10)

    engine = NavigationEngine(graph, traffic, cost_model, global_router, local_opt, safety_filter)

    # 1. 真實台北通勤路線：台北車站 (25.0478, 121.5170) -> 內湖科學園區瑞光路 (25.0797, 121.5750)
    origin = GeoPoint(25.0478, 121.5170)
    dest = GeoPoint(25.0797, 121.5750)

    t_g0 = time.perf_counter()
    route = engine.start_navigation(origin, dest)
    global_ms = (time.perf_counter() - t_g0) * 1000
    print(f"[初始規劃 Global A*] 經過 {len(route.node_ids)} 個路口 | 預估時間: {route.estimated_time_sec/60:.1f} 分鐘 | 耗時: {global_ms:.2f} ms")

    # 2. 模擬車子開到路線第 15 個路口，前方第 25~35 段路突然發生重大事故大塞車 (車速降至 1.2 m/s)
    curr_idx = 15
    curr_node = route.node_ids[curr_idx]
    for congested_eid in route.edge_ids[25:35]:
        traffic.inject_congestion(congested_eid, speed_mps=1.2)

    vehicle = VehicleState(
        position=graph.get_node_coord(curr_node),
        speed_mps=13.89,
        heading=90.0,
        current_edge_id=route.edge_ids[curr_idx]
    )

    # 3. 測算 Local Opt 局部重規劃耗時
    decision = engine.on_periodic_tick(vehicle)

    # 4. 對照組：如果用傳統方式在同一個塞車時間點重跑一次 Global A*
    t_g1 = time.perf_counter()
    _ = global_router.find_path(graph, vehicle.position, dest)
    global_reroute_ms = (time.perf_counter() - t_g1) * 1000

    print(f"[自動改道決策] 是否改道: {decision.is_rerouted} | 原因: {decision.reason} | 省下時間: {decision.time_saved_sec:.1f} 秒")
    print(f"[核心效能對比] Global A* 重算耗時: {global_reroute_ms:.2f} ms  vs.  Local Opt 局部重算耗時: {decision.compute_time_ms:.2f} ms")
    print(f"[加速倍率] Local Opt 速度提升: {global_reroute_ms / max(decision.compute_time_ms, 0.001):.1f}x")