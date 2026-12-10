import pickle
import osmnx as ox
import networkx as nx
from fast_graph import FastDictGraph

def build_full_taiwan_cache(output_path: str = "taiwan_full.pkl"):
    # 1. 各大都會區完整市區路網 (含所有巷弄與市區道路)
    metro_boxes = {
        "Kaohsiung": (120.2400, 22.5800, 120.3800, 22.7200),  # 高雄 (含中山大學/西子灣、左營、三民、前鎮)
        "Tainan":    (120.1600, 22.9600, 120.2800, 23.0600),  # 台南市區
        "Chiayi":    (120.4100, 23.4500, 120.5100, 23.5800),  # 嘉義 (含民雄中正大學、嘉義市區)
        "Taichung":  (120.5800, 24.1000, 120.7300, 24.2100),  # 台中 (含逢甲大學、台中車站、七期)
        "Taoyuan":   (121.2000, 24.9400, 121.3500, 25.0600),  # 桃園中壢
        "Taipei":    (121.4600, 24.9700, 121.6500, 25.1300),  # 大台北都會區
    }

    graphs = []
    for city, bbox in metro_boxes.items():
        print(f"正在下載 {city} 完整市區路網...")
        try:
            G_city = ox.graph_from_bbox(bbox=bbox, network_type="drive")
        except TypeError:
            G_city = ox.graph_from_bbox(bbox[3], bbox[1], bbox[2], bbox[0], network_type="drive")
        graphs.append(G_city)

    # 2. 下載串聯全台灣的「國道 + 快速道路 + 省道主幹道骨架」，確保跨縣市 100% 連通！
    print("正在下載全台灣跨縣市國道與省道主幹道骨架...")
    taiwan_bbox = (120.0500, 22.5000, 121.8000, 25.2000)
    backbone_filter = '["highway"~"motorway|motorway_link|trunk|trunk_link|primary|primary_link"]'
    try:
        G_backbone = ox.graph_from_bbox(bbox=taiwan_bbox, network_type="drive", custom_filter=backbone_filter)
    except TypeError:
        G_backbone = ox.graph_from_bbox(25.2000, 22.5000, 121.8000, 120.0500, network_type="drive", custom_filter=backbone_filter)
    graphs.append(G_backbone)

    # 3. 合併所有圖層並只保留「最大強連通分量」，確保任意兩點皆可互通！
    print("正在合併圖層並執行全島強連通拓撲驗證...")
    G_merged = nx.compose_all(graphs)
    G_final = ox.truncate.largest_component(G_merged, strongly=True)

    fast_graph = FastDictGraph()
    for nid, data in G_final.nodes(data=True):
        fast_graph.add_node(str(nid), lat=data["y"], lon=data["x"])

    for u, v, key, data in G_final.edges(data=True, keys=True):
        if str(u) == str(v):
            continue
        edge_id = f"{u}_{v}_{key}"
        length_m = float(data.get("length", 50.0))
        maxspeed = data.get("maxspeed", 50)
        if isinstance(maxspeed, list):
            maxspeed = maxspeed[0]
        try:
            speed_kmh = float(str(maxspeed).split()[0])
        except ValueError:
            speed_kmh = 50.0

        lanes_raw = data.get("lanes", 2)
        if isinstance(lanes_raw, list):
            lanes_raw = lanes_raw[0]
        try:
            lanes = int(str(lanes_raw))
        except ValueError:
            lanes = 2

        highway_type = str(data.get("highway", ""))
        motorcycle_banned = (
            data.get("motorcycle") == "no"
            or "motorway" in highway_type
            or "trunk" in highway_type
            or speed_kmh > 60
        )
        road_name = data.get("name", "省道/市區道路")
        if isinstance(road_name, list):
            road_name = road_name[0]

        fast_graph.add_edge(edge_id, str(u), str(v), length_m=length_m, speed_limit_mps=speed_kmh / 3.6)
        fast_graph.edges[edge_id]["lanes"] = lanes
        fast_graph.edges[edge_id]["motorcycle_banned"] = motorcycle_banned
        fast_graph.edges[edge_id]["road_name"] = str(road_name)

    with open(output_path, "wb") as f:
        pickle.dump(fast_graph, f)
    print(f"✅ 全台灣連通路網建置完成！共 {len(fast_graph.nodes)} 個路口, {len(fast_graph.edges)} 條路段 -> {output_path}")

if __name__ == "__main__":
    build_full_taiwan_cache()