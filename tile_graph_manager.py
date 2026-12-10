import os
import pickle
from typing import Tuple, Set
from fast_graph import FastDictGraph
from astar_utils import haversine_meters
from models import GeoPoint

# 多組全球 Overpass 備援伺服器，避免德國主站逾時卡死
OVERPASS_MIRRORS = [
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
]

class GlobalTileGraphManager:
    """全球任意位置按需圖資引擎：支援多鏡像備援與本地覆蓋檢查"""
    def __init__(self, cache_dir: str = "map_tiles"):
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)
        self.graph = FastDictGraph()
        self.loaded_keys: Set[str] = set()

        for fname in os.listdir(cache_dir):
            if fname.endswith(".pkl"):
                with open(os.path.join(cache_dir, fname), "rb") as f:
                    self._merge_graph(pickle.load(f))
                self.loaded_keys.add(fname)

        for legacy in ("taiwan_full.pkl", "taiwan_graph.pkl", "taipei_graph.pkl"):
            if os.path.exists(legacy):
                with open(legacy, "rb") as f:
                    self._merge_graph(pickle.load(f))
                print(f"[全球圖資引擎] 已載入本地快取: {legacy} ({len(self.graph.nodes)} 路口)")

    def _has_nearby_node(self, lat: float, lon: float, radius_m: float = 1500.0) -> bool:
        """檢查目前記憶體圖資是否已經覆蓋該座標附近"""
        pt = GeoPoint(lat, lon)
        for nid in self.graph.nodes.keys():
            if haversine_meters(pt, self.graph.get_node_coord(nid)) <= radius_m:
                return True
        return False

    def ensure_coverage(self, lat1: float, lon1: float, lat2: float, lon2: float) -> None:
        # 若起終點附近都已經有本地快取節點，直接跳過下載
        has_start = self._has_nearby_node(lat1, lon1)
        has_end = self._has_nearby_node(lat2, lon2)
        if has_start and has_end:
            return

        dist_m = haversine_meters(GeoPoint(lat1, lon1), GeoPoint(lat2, lon2))

        if dist_m <= 60000:
            pad = 0.03
            bbox = (min(lat1, lat2) - pad, max(lat1, lat2) + pad, min(lon1, lon2) - pad, max(lon1, lon2) + pad)
            key = f"local_{round(bbox[0],2)}_{round(bbox[2],2)}_{round(bbox[1],2)}_{round(bbox[3],2)}.pkl"
            self._fetch_and_merge(key, bbox, backbone_only=False)
        else:
            pad_city = 0.06
            if not has_start:
                b_start = (lat1 - pad_city, lat1 + pad_city, lon1 - pad_city, lon1 + pad_city)
                self._fetch_and_merge(f"city_{round(lat1,1)}_{round(lon1,1)}.pkl", b_start, backbone_only=False)
            if not has_end:
                b_end = (lat2 - pad_city, lat2 + pad_city, lon2 - pad_city, lon2 + pad_city)
                self._fetch_and_merge(f"city_{round(lat2,1)}_{round(lon2,1)}.pkl", b_end, backbone_only=False)

            b_corridor = (min(lat1, lat2) - 0.1, max(lat1, lat2) + 0.1, min(lon1, lon2) - 0.1, max(lon1, lon2) + 0.1)
            self._fetch_and_merge(
                f"corr_{round(b_corridor[0],1)}_{round(b_corridor[2],1)}_{round(b_corridor[1],1)}_{round(b_corridor[3],1)}.pkl",
                b_corridor,
                backbone_only=True
            )

    def _download_with_mirrors(self, bbox: Tuple[float, float, float, float], backbone_only: bool):
        import osmnx as ox
        south, north, west, east = bbox
        cf = '["highway"~"motorway|motorway_link|trunk|trunk_link|primary|primary_link|secondary"]' if backbone_only else None

        ox.settings.requests_timeout = 25  # 縮短單次逾時，連不上立刻換下一台

        last_err = None
        for url in OVERPASS_MIRRORS:
            try:
                ox.settings.overpass_url = url
                print(f"  -> 嘗試從 {url.split('/')[2]} 下載...")
                try:
                    return ox.graph_from_bbox(bbox=(west, south, east, north), network_type="drive", custom_filter=cf)
                except TypeError:
                    return ox.graph_from_bbox(north, south, east, west, network_type="drive", custom_filter=cf)
            except Exception as e:
                last_err = e
                print(f"  -> {url.split('/')[2]} 失敗，切換下一個備援站...")
        raise last_err

    def _fetch_and_merge(self, cache_filename: str, bbox: Tuple[float, float, float, float], backbone_only: bool) -> None:
        if cache_filename in self.loaded_keys:
            return
        cache_path = os.path.join(self.cache_dir, cache_filename)
        if os.path.exists(cache_path):
            with open(cache_path, "rb") as f:
                self._merge_graph(pickle.load(f))
            self.loaded_keys.add(cache_filename)
            return

        try:
            import osmnx as ox
            print(f"[全球圖資引擎] 正在自動建置區域路網: {cache_filename} ...")
            G = self._download_with_mirrors(bbox, backbone_only)
            G = ox.truncate.largest_component(G, strongly=True)
            sub_g = FastDictGraph()

            for nid, data in G.nodes(data=True):
                sub_g.add_node(str(nid), lat=data["y"], lon=data["x"])

            for u, v, key, data in G.edges(data=True, keys=True):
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
                road_name = data.get("name", "市區道路")
                if isinstance(road_name, list):
                    road_name = road_name[0]

                sub_g.add_edge(edge_id, str(u), str(v), length_m=length_m, speed_limit_mps=speed_kmh / 3.6)
                sub_g.edges[edge_id]["lanes"] = lanes
                sub_g.edges[edge_id]["motorcycle_banned"] = motorcycle_banned
                sub_g.edges[edge_id]["road_name"] = str(road_name)

            with open(cache_path, "wb") as f:
                pickle.dump(sub_g, f)
            self._merge_graph(sub_g)
            self.loaded_keys.add(cache_filename)
            print(f"[全球圖資引擎] {cache_filename} 建置完成 ({len(sub_g.nodes)} 路口)")
        except Exception as e:
            print(f"[全球圖資引擎] {cache_filename} 所有備援站皆下載失敗: {e}")

    def _merge_graph(self, sub_g: FastDictGraph) -> None:
        self.graph.nodes.update(sub_g.nodes)
        for eid, edata in sub_g.edges.items():
            if eid not in self.graph.edges:
                self.graph.edges[eid] = edata
                self.graph.adj.setdefault(edata["u"], []).append((edata["v"], eid))