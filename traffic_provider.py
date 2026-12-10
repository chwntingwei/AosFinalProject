import time
import requests
from typing import Dict, Optional, Tuple
from interfaces import TrafficProviderProtocol

class MockTrafficProvider(TrafficProviderProtocol):
    def __init__(self):
        self._speeds: Dict[str, float] = {}

    def inject_congestion(self, edge_id: str, speed_mps: float):
        self._speeds[edge_id] = speed_mps

    def get_current_speed_mps(self, edge_id: str, default_speed_mps: float) -> float:
        return self._speeds.get(edge_id, default_speed_mps)


class RealTimeTrafficProvider(MockTrafficProvider):
    """整合 TomTom 即時車流 API 與 60 秒快取，同時相容手動模擬塞車"""
    def __init__(self, api_key: str = ""):
        super().__init__()
        self.api_key = api_key
        self._flow_cache: Dict[Tuple[float, float], Tuple[float, float, float]] = {}
        self.cache_ttl_sec = 60.0

    def fetch_real_speed_kmh(self, lat: float, lon: float, api_key_override: str = "") -> Optional[Tuple[float, float]]:
        key = api_key_override or self.api_key
        if not key or "請貼上" in key:
            return None

        cache_key = (round(lat, 3), round(lon, 3))
        now = time.time()
        if cache_key in self._flow_cache:
            curr, free, ts = self._flow_cache[cache_key]
            if now - ts < self.cache_ttl_sec:
                return (curr, free)

        try:
            url = f"https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json?point={lat},{lon}&key={key}"
            resp = requests.get(url, timeout=4)
            if resp.status_code == 200:
                flow = resp.json().get("flowSegmentData", {})
                curr_kmh = float(flow.get("currentSpeed", 50.0))
                free_kmh = max(1.0, float(flow.get("freeFlowSpeed", 50.0)))
                self._flow_cache[cache_key] = (curr_kmh, free_kmh, now)
                return (curr_kmh, free_kmh)
        except Exception:
            pass
        return None