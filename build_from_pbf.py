import math
import pickle
import osmium
from fast_graph import FastDictGraph

DRIVE_HIGHWAYS = {
    "motorway", "motorway_link", "trunk", "trunk_link",
    "primary", "primary_link", "secondary", "secondary_link",
    "tertiary", "tertiary_link", "residential", "unclassified"
}

def haversine_m(lat1, lon1, lat2, lon2):
    R = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2 * R * math.asin(math.sqrt(a))

class TaiwanRoadHandler(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.graph = FastDictGraph()
        self.edge_count = 0

    def way(self, w):
        hw = w.tags.get("highway")
        if hw not in DRIVE_HIGHWAYS or len(w.nodes) < 2:
            return

        oneway = w.tags.get("oneway", "no") in ("yes", "true", "1") or hw in ("motorway", "motorway_link")
        road_name = w.tags.get("name", "市區道路")
        try:
            speed_kmh = float(str(w.tags.get("maxspeed", "50")).split()[0])
        except ValueError:
            speed_kmh = 90.0 if "motorway" in hw else (70.0 if "trunk" in hw else 50.0)
        try:
            lanes = int(str(w.tags.get("lanes", "2")).split(";")[0])
        except ValueError:
            lanes = 2

        motorcycle_banned = (
            w.tags.get("motorcycle") == "no"
            or "motorway" in hw
            or "trunk" in hw
            or speed_kmh > 60
        )

        valid_nodes = [n for n in w.nodes if n.location.valid()]
        for i in range(len(valid_nodes) - 1):
            u, v = valid_nodes[i], valid_nodes[i + 1]
            u_id, v_id = str(u.ref), str(v.ref)
            if u_id == v_id:
                continue

            if u_id not in self.graph.nodes:
                self.graph.add_node(u_id, lat=u.location.lat, lon=u.location.lon)
            if v_id not in self.graph.nodes:
                self.graph.add_node(v_id, lat=v.location.lat, lon=v.location.lon)

            dist = max(1.0, haversine_m(u.location.lat, u.location.lon, v.location.lat, v.location.lon))
            speed_mps = speed_kmh / 3.6

            eid = f"{u_id}_{v_id}_{self.edge_count}"
            self.edge_count += 1
            self.graph.add_edge(eid, u_id, v_id, length_m=dist, speed_limit_mps=speed_mps)
            self.graph.edges[eid].update({"lanes": lanes, "motorcycle_banned": motorcycle_banned, "road_name": road_name})

            if not oneway:
                rev_eid = f"{v_id}_{u_id}_{self.edge_count}"
                self.edge_count += 1
                self.graph.add_edge(rev_eid, v_id, u_id, length_m=dist, speed_limit_mps=speed_mps)
                self.graph.edges[rev_eid].update({"lanes": lanes, "motorcycle_banned": motorcycle_banned, "road_name": road_name})

if __name__ == "__main__":
    print("正在離線解析 taiwan-latest.osm.pbf（完全不需連網）...")
    handler = TaiwanRoadHandler()
    handler.apply_file("taiwan-latest.osm.pbf", locations=True)
    with open("taiwan_full.pkl", "wb") as f:
        pickle.dump(handler.graph, f)
    print(f"✅ 完成！共 {len(handler.graph.nodes)} 個路口, {len(handler.graph.edges)} 條路段 -> taiwan_full.pkl")