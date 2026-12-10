import json
import os
from typing import List, Dict, Any, Optional, Tuple
from models import GeoPoint
from astar_utils import haversine_meters

DEFAULT_CAMERAS = [
    {"id": "tc_1", "lat": 24.1632, "lon": 120.6478, "limit_kmh": 50, "type": "固定測速", "road": "台灣大道三段"},
    {"id": "tc_2", "lat": 24.1518, "lon": 120.6635, "limit_kmh": 50, "type": "固定測速", "road": "台灣大道二段"},
    {"id": "tc_3", "lat": 24.1725, "lon": 120.6462, "limit_kmh": 50, "type": "闖紅燈+測速", "road": "河南路二段"},
    {"id": "tc_4", "lat": 24.1425, "lon": 120.6830, "limit_kmh": 50, "type": "固定測速", "road": "中清路一段"},
    {"id": "tc_5", "lat": 24.1680, "lon": 120.6380, "limit_kmh": 60, "type": "固定測速", "road": "環中路二段"},
    {"id": "kh_1", "lat": 22.6345, "lon": 120.2812, "limit_kmh": 50, "type": "固定測速", "road": "鼓山二路"},
    {"id": "kh_2", "lat": 22.6520, "lon": 120.2925, "limit_kmh": 50, "type": "固定測速", "road": "中華一路"},
    {"id": "kh_3", "lat": 22.6648, "lon": 120.3032, "limit_kmh": 50, "type": "闖紅燈+測速", "road": "博愛二路"},
    {"id": "kh_4", "lat": 22.6285, "lon": 120.3015, "limit_kmh": 50, "type": "固定測速", "road": "中山一路"},
    {"id": "tp_1", "lat": 25.0462, "lon": 121.5318, "limit_kmh": 50, "type": "固定測速", "road": "忠孝東路二段"},
    {"id": "tp_2", "lat": 25.0630, "lon": 121.5520, "limit_kmh": 50, "type": "固定測速", "road": "民權東路三段"},
    {"id": "tp_3", "lat": 25.0335, "lon": 121.5535, "limit_kmh": 50, "type": "闖紅燈+測速", "road": "信義路四段"},
    {"id": "tp_4", "lat": 25.0765, "lon": 121.5712, "limit_kmh": 50, "type": "固定測速", "road": "瑞光路"},
    {"id": "tp_5", "lat": 25.1725, "lon": 121.4368, "limit_kmh": 50, "type": "固定測速", "road": "淡水區中正路"},
]


class SpeedCameraDetector:
    def __init__(self, json_path: str = "speed_cameras.json"):
        self.cameras: List[Dict[str, Any]] = list(DEFAULT_CAMERAS)
        if os.path.exists(json_path):
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list) and len(data) > 0:
                    self.cameras = data
            except Exception:
                pass
        self.cam_grid: Dict[Tuple[int, int], List[Dict[str, Any]]] = {}
        self._build_spatial_index()

    def _build_spatial_index(self) -> None:
        """建立約 110m 網格空間索引，供最少測速路由快速查詢"""
        self.cam_grid.clear()
        for cam in self.cameras:
            gx = int(cam["lat"] * 1000)
            gy = int(cam["lon"] * 1000)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    self.cam_grid.setdefault((gx + dx, gy + dy), []).append(cam)

    def has_camera_near_point(self, lat: float, lon: float, radius_m: float = 90.0) -> bool:
        """O(1) 網格查詢指定座標周邊是否有測速照相"""
        candidates = self.cam_grid.get((int(lat * 1000), int(lon * 1000)))
        if not candidates:
            return False
        pt = GeoPoint(lat, lon)
        for cam in candidates:
            if haversine_meters(pt, GeoPoint(cam["lat"], cam["lon"])) <= radius_m:
                return True
        return False

    def find_cameras_along_route(self, coords: List[GeoPoint], corridor_m: float = 150.0) -> List[Dict[str, Any]]:
        if not coords:
            return []
        lats = [p.lat for p in coords]
        lons = [p.lon for p in coords]
        min_lat, max_lat = min(lats) - 0.006, max(lats) + 0.006
        min_lon, max_lon = min(lons) - 0.006, max(lons) + 0.006

        found = []
        step = max(1, len(coords) // 120)
        sampled = coords[::step]
        for cam in self.cameras:
            if not (min_lat <= cam["lat"] <= max_lat and min_lon <= cam["lon"] <= max_lon):
                continue
            cam_pt = GeoPoint(cam["lat"], cam["lon"])
            if any(haversine_meters(p, cam_pt) <= corridor_m for p in sampled):
                found.append(cam)
        return found

    def check_nearby_camera(self, pos: GeoPoint, warn_distance_m: float = 500.0) -> Optional[Dict[str, Any]]:
        """提前 500 公尺偵測最近的測速照相點"""
        nearest = None
        min_dist = warn_distance_m
        for cam in self.cameras:
            d = haversine_meters(pos, GeoPoint(cam["lat"], cam["lon"]))
            if d <= min_dist:
                min_dist = d
                nearest = {
                    "id": cam["id"],
                    "lat": cam["lat"],
                    "lon": cam["lon"],
                    "distance_m": round(d),
                    "limit_kmh": cam.get("limit_kmh", 50),
                    "type": cam.get("type", "固定測速"),
                    "road": cam.get("road", "前方路段"),
                    "alert_sound": "radar_beep",
                }
        return nearest
