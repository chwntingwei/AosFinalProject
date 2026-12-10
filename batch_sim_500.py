import csv
import random
import time
from typing import Dict, List, Tuple
import requests

BASE = "http://127.0.0.1:8000/api/v1"

REGIONS: List[Tuple[str, Tuple[float, float], Tuple[float, float], Tuple[float, float]]] = [
    ("台北信義101跨年圈", (25.0479, 121.5170), (25.0339, 121.5645), (25.0412, 121.5435)),
    ("新北板橋新板特區線", (25.0143, 121.4637), (25.0258, 121.4725), (25.0201, 121.4680)),
    ("台中台灣大道主幹", (24.1374, 120.6869), (24.1632, 120.6478), (24.1518, 120.6635)),
    ("台中逢甲夜市商圈", (24.1558, 120.6630), (24.1788, 120.6467), (24.1680, 120.6520)),
    ("台南奇美博物館線", (22.9971, 120.2126), (22.9346, 120.2260), (22.9655, 120.2201)),
    ("高雄三多巨蛋幹道線", (22.6138, 120.3045), (22.6648, 120.3032), (22.6395, 120.3025)),
    ("高雄夢時代跨年線", (22.6314, 120.3018), (22.5951, 120.3069), (22.6138, 120.3045)),
    ("桃園藝文特區主幹線", (24.9892, 121.3135), (25.0165, 121.3012), (25.0025, 121.3075)),
]

ALL_EVENTS = [
    "jam_reroute",
    "speed_cam_500m",
    "dest_jam_park",
    "redlight_park",
    "mid_detour",
    "mode_constraint",
]

def build_500_scenarios(seed: int = 2026) -> List[Dict]:
    rng = random.Random(seed)
    scenarios = []
    tier_plan = [("Tier1_單一基準", 100, 1, 1), ("Tier2_多事件交錯", 250, 2, 3), ("Tier3_極限全開", 150, 4, 6)]

    ep_id = 1
    for tier_name, count, min_k, max_k in tier_plan:
        for _ in range(count):
            region_name, orig, dest, mid = rng.choice(REGIONS)
            jitter = lambda pt: (round(pt[0] + rng.uniform(-0.0006, 0.0006), 5), round(pt[1] + rng.uniform(-0.0006, 0.0006), 5))
            k = rng.randint(min_k, max_k)
            events = set(rng.sample(ALL_EVENTS, k))
            mode = rng.choice(["scooter", "min_cam"]) if "mode_constraint" in events else rng.choice(["fastest", "scooter", "min_cam"])

            scenarios.append({
                "id": ep_id,
                "tier": tier_name,
                "region": region_name,
                "mode": mode,
                "origin": jitter(orig),
                "dest": jitter(dest),
                "mid": jitter(mid),
                "events": sorted(events),
            })
            ep_id += 1
    return scenarios

def run_500_batch():
    scenarios = build_500_scenarios()
    scenarios.sort(key=lambda x: (x["mode"], x["id"]))
    sess = requests.Session()
    results_rows = []

    print("=" * 72)
    print("🚀 啟動 TaiwanFlow 3D 500 筆漸進式組合測資與 RL 訓練")
    print("=" * 72)

    t_all_start = time.perf_counter()
    ok_count = 0
    total_saved_sec = 0.0
    latencies_ms = []
    first_err_printed = False

    for step_idx, sc in enumerate(scenarios, start=1):
        t0 = time.perf_counter()
        evs = set(sc["events"])
        had_jam_event = 1.0 if "jam_reroute" in evs else 0.0
        did_reroute = False
        had_early_park = 1.0 if ("redlight_park" in evs or "dest_jam_park" in evs) else 0.0
        had_detour = 1.0 if "mid_detour" in evs else 0.0
        saved_sec = 0.0
        status_ok = True

        try:
            rl_state = sess.get(f"{BASE}/rl/status", timeout=5).json()
            cur_early_km = rl_state.get("early_parking_km", 1.5)

            waypoints = [{"lat": sc["mid"][0], "lon": sc["mid"][1], "name": "中途停靠點"}] if "mid_detour" in evs else []
            r_start = sess.post(f"{BASE}/route/start", json={
                "origin_lat": sc["origin"][0], "origin_lon": sc["origin"][1],
                "dest_lat": sc["dest"][0], "dest_lon": sc["dest"][1],
                "dest_name": sc["region"],
                "city_guide_enabled": True,
                "waypoints": waypoints,
                "mode": sc["mode"],
                "compute_alt": False
            }, timeout=15)
            if r_start.status_code != 200:
                raise RuntimeError(f"HTTP {r_start.status_code}: {r_start.text[:200]}")

            route = r_start.json()["routes"][0]
            poly = route["polyline"]

            if "jam_reroute" in evs and len(poly) > 4:
                sess.post(f"{BASE}/route/inject_jam?current_idx=2", timeout=5)
                pos = poly[min(3, len(poly) - 1)]
                tick_res = sess.post(f"{BASE}/route/tick", json={
                    "lat": pos["lat"], "lon": pos["lon"], "speed_mps": 12.0, "heading": 90.0
                }, timeout=10).json()
                if tick_res.get("is_rerouted"):
                    did_reroute = True
                    saved_sec = float(tick_res.get("time_saved_sec", 0.0))
                    total_saved_sec += saved_sec

            if "speed_cam_500m" in evs:
                sess.post(f"{BASE}/tts/roast_text", json={"event_type": "speed_cam", "dist": 450, "limit": 50}, timeout=5)

            if "redlight_park" in evs and poly:
                cur_pt = poly[len(poly) // 2]
                sess.post(f"{BASE}/explore/parking", json={"lat": cur_pt["lat"], "lon": cur_pt["lon"], "category": "parking"}, timeout=5)

            if "dest_jam_park" in evs:
                sess.post(f"{BASE}/explore/parking", json={"lat": sc["dest"][0], "lon": sc["dest"][1], "category": "parking"}, timeout=5)

            jam_failed = ("jam_reroute" in evs and not did_reroute)
            park_too_late = ("dest_jam_park" in evs and cur_early_km < 1.35)
            is_success = not (jam_failed or park_too_late)

            fb = sess.post(f"{BASE}/rl/feedback", json={
                "success": is_success,
                "had_jam_reroute": had_jam_event,
                "had_early_parking": had_early_park,
                "had_detour": had_detour
            }, timeout=5).json()

            ok_count += 1
        except Exception as e:
            status_ok = False
            if not first_err_printed:
                print(f"⚠️ 第 {step_idx} 筆發生錯誤: {e}")
                first_err_printed = True
            fb = {"win_rate": 0, "updated_weights": {}}

        dt_ms = round((time.perf_counter() - t0) * 1000, 2)
        latencies_ms.append(dt_ms)

        results_rows.append({
            "step": step_idx,
            "episode": sc["id"],
            "tier": sc["tier"],
            "region": sc["region"],
            "mode": sc["mode"],
            "event_count": len(sc["events"]),
            "events": "+".join(sc["events"]),
            "status_ok": status_ok,
            "rerouted": int(did_reroute),
            "saved_sec": saved_sec,
            "latency_ms": dt_ms,
            "rl_win_rate": fb.get("win_rate", 0),
            "reroute_thresh": fb.get("updated_weights", {}).get("reroute_threshold_sec", 60.0),
            "early_park_km": fb.get("updated_weights", {}).get("early_parking_km", 1.5),
        })

        if step_idx % 50 == 0:
            w = fb.get("updated_weights", {})
            print(
                f"進度 [{step_idx:3d}/500] | 模式: {sc['mode']:7s} | 平均耗時: {sum(latencies_ms[-50:])/50:.1f} ms | "
                f"RL 勝率: {fb.get('win_rate', 0)}% | 改道門檻: {w.get('reroute_threshold_sec')}s | 提早找車位: {w.get('early_parking_km')}km"
            )

    total_sec = round(time.perf_counter() - t_all_start, 2)
    csv_path = "sim_500_results.csv"
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(results_rows[0].keys()))
        writer.writeheader()
        writer.writerows(results_rows)

    print("\n" + "=" * 72)
    print(f"✅ 500 筆組合測試全部完成！總耗時: {total_sec} 秒 | 系統通過率: {ok_count}/500 ({ok_count/5:.1f}%)")
    print(f"⏱️ 平均單趟全事件處理延遲: {sum(latencies_ms)/len(latencies_ms):.2f} ms | 累計避塞省時: {round(total_saved_sec)} 秒")
    print(f"📄 完整數據與 RL 收斂歷程已匯出至: {csv_path}")
    print("=" * 72)

if __name__ == "__main__":
    run_500_batch()
