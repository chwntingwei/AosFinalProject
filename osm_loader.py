# osm_loader.py
import pickle
from fast_graph import FastDictGraph

def build_taiwan_graph_cache(output_pkl_path: str = "taiwan_graph.pkl"):
    import osmnx as ox
    import networkx as nx

    # 分別抓取「台中核心都會區」與「大台北都會區」完整路網，速度快且 100% 不會被伺服器截斷
    regions = {
        "Taichung": (120.5500, 24.0800, 120.7500, 24.2200),  # 涵蓋台中車站、逢甲、七期、大里、烏日、北屯
        "Taipei":   (121.4570, 24.9600, 121.6650, 25.1450),  # 涵蓋雙北核心市區
    }

    graphs = []
    for name, bbox in regions.items():
        print(f"正在下載 {name} 完整路網...")
        try:
            G_part = ox.graph_from_bbox(bbox=bbox, network_type="drive")
        except TypeError:
            G_part = ox.graph_from_bbox(bbox[3], bbox[1], bbox[2], bbox[0], network_type="drive")
        # 關鍵：只保留最大強連通分量，徹底消除死胡同與孤島節點！
        G_part = ox.truncate.largest_component(G_part, strongly=True)
        print(f"  -> {name} 強連通路網保留 {len(G_part.nodes)} 個路口, {len(G_part.edges)} 條路段")
        graphs.append(G_part)

    G = nx.compose_all(graphs)

    fast_graph = FastDictGraph()
    for nid, data in G.nodes(data=True):
        fast_graph.add_node(str(nid), lat=data["y"], lon=data["x"])

    for u, v, key, data in G.edges(data=True, keys=True):
        if str(u) == str(v):
            continue  # 排除自我迴圈邊
        edge_id = f"{u}_{v}_{key}"
        length_m = float(data.get("length", 50.0))
        maxspeed = data.get("maxspeed", 50)
        if isinstance(maxspeed, list):
            maxspeed = maxspeed[0]
        try:
            speed_kmh = float(str(maxspeed).split()[0])
        except ValueError:
            speed_kmh = 50.0
        fast_graph.add_edge(edge_id, str(u), str(v), length_m=length_m, speed_limit_mps=speed_kmh / 3.6)

    with open(output_pkl_path, "wb") as f:
        pickle.dump(fast_graph, f)
    print(f"✅ 全部完成！總計 {len(fast_graph.nodes)} 個強連通路口，已儲存至 {output_pkl_path}")