from dataclasses import dataclass
from typing import List

@dataclass(frozen=True)
class GeoPoint:
    lat: float
    lon: float

@dataclass
class VehicleState:
    position: GeoPoint
    speed_mps: float
    heading: float
    current_edge_id: str

@dataclass
class RoutePlan:
    node_ids: List[str]
    edge_ids: List[str]
    coordinates: List[GeoPoint]
    estimated_time_sec: float

@dataclass
class RerouteDecision:
    is_rerouted: bool
    active_route: RoutePlan
    time_saved_sec: float
    reason: str
    compute_time_ms: float