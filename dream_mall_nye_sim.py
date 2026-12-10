import requests

BASE = "http://127.0.0.1:8000/api/v1"

ORIGIN = (22.6265, 120.2662)
DRINK_STOP = (22.6138, 120.3045)
DREAM_MALL = (22.5951, 120.3069)

def post_json(url, payload=None, timeout=15):
    r = requests.post(url, json=payload, timeout=timeout)
    if r.status_code != 200:
        raise RuntimeError(f"API 錯誤 [{r.status_code}] {url}\n回應內容: {r.text}")
    return r.json()

def get_roast(event_type, **kwargs):
    data = post_json(f"{BASE}/tts/roast_text", {"event_type": event_type, **kwargs}, timeout=5)
    return data.get("text", "")

def run_simulation():
    print("=" * 65)
    print("啟動虛擬機測試劇本：高雄夢時代跨年（機車模式）")
    print("=" * 65)

    # 1. 初始路線規劃
    print("\n[階段 1] 規劃路線：西子灣 -> 高雄夢時代（機車模式）")
    route = post_json(f"{BASE}/route/start", {
        "origin_lat": ORIGIN[0], "origin_lon": ORIGIN[1],
        "dest_lat": DREAM_MALL[0], "dest_lon": DREAM_MALL[1],
        "dest_name": "高雄夢時代購物中心",
        "city_guide_enabled": True,
        "mode": "scooter"
    })["routes"][0]
    polyline = route["polyline"]
    print(f"   初始路線完成 | 距離: {route['distance_km']} km | 預估時間: {round(route['estimated_time_sec']/60, 1)} 分 | 沿線測速: {len(route['speed_cameras'])} 支")

    # 2. 模擬行駛並注入前方嚴重塞車
    print("\n[階段 2] 模擬跨年車潮：於前方路段注入嚴重壅塞...")
    post_json(f"{BASE}/route/inject_jam?current_idx=3", timeout=5)
    pos = polyline[min(4, len(polyline) - 1)]
    tick_res = post_json(f"{BASE}/route/tick", {
        "lat": pos["lat"], "lon": pos["lon"], "speed_mps": 11.0, "heading": 120.0
    }, timeout=10)

    had_reroute = 1.0 if tick_res["is_rerouted"] else 0.0
    if tick_res["is_rerouted"]:
        print(f"   自動改道成功！耗時 {tick_res['compute_time_ms']} ms | 省下 {tick_res['time_saved_sec']} 秒")
        print(f"   語音播報：「{get_roast('jam_reroute', saved=int(tick_res['time_saved_sec']))}」")
    else:
        print(f"   未觸發改道（原因: {tick_res['reason']} | 耗時 {tick_res['compute_time_ms']} ms）")

    # 3. 模擬前方 500 公尺虛擬測速照相
    print("\n[階段 3] 觸發前方 500 公尺虛擬測速照相預警...")
    print(f"   語音播報：「{get_roast('speed_cam', dist=480, limit=50)}」")

    # 4. 中途臨時買飲料
    print("\n[階段 4] 停等紅燈解鎖操作：中途插入『三多商圈手搖飲』停靠點...")
    detour_route = post_json(f"{BASE}/route/start", {
        "origin_lat": pos["lat"], "origin_lon": pos["lon"],
        "dest_lat": DREAM_MALL[0], "dest_lon": DREAM_MALL[1],
        "dest_name": "高雄夢時代購物中心",
        "waypoints": [{"lat": DRINK_STOP[0], "lon": DRINK_STOP[1], "name": "三多商圈飲料店"}],
        "mode": "scooter"
    })["routes"][0]
    print(f"   順路停靠重算完成 | 新總距離: {detour_route['distance_km']} km | 預估時間: {round(detour_route['estimated_time_sec']/60, 1)} 分")

    # 5. 接近夢時代提早找車位
    r_rl = requests.get(f"{BASE}/rl/status", timeout=5)
    early_km = r_rl.json().get("early_parking_km", 1.5) if r_rl.status_code == 200 else 1.5
    print(f"\n[階段 5] 夢時代周邊嚴重壅塞！依 RL 模型提早於 {early_km} 公里外掃描車位...")
    spots = post_json(f"{BASE}/explore/parking", {
        "lat": DREAM_MALL[0], "lon": DREAM_MALL[1], "category": "parking"
    }, timeout=10).get("spots", [])
    if spots:
        best = spots[0]
        print(f"   鎖定最佳外圍車位：{best['name']} | 距離 {best['distance_m']}m | 剩 {best['available_spaces']} 格 | {best['price_text']}")
        print(f"   語音播報：「{get_roast('parking_jam', dist=int(early_km * 1000), price=best['price_text'].split('（')[0])}」")

    # 6. 二元評分送進 RL 模型訓練
    print("\n[階段 6] 行程結束，請輸入本次導航體驗評分（1 = 成功, 0 = 失敗）：")
    user_in = input("請輸入 1 或 0 (直接按 Enter 預設 1): ").strip()
    is_success = (user_in != "0")

    fb = post_json(f"{BASE}/rl/feedback", {
        "success": is_success,
        "had_jam_reroute": had_reroute,
        "had_early_parking": 1.0 if spots else 0.0,
        "had_detour": 1.0
    }, timeout=5)

    print("\n" + "=" * 65)
    print(f"RL 線上訓練完成 | 本次獎勵: {fb['reward']:+.1f} | 歷史成功率: {fb['win_rate']}%")
    print(f"更新後模型權重: {fb['updated_weights']}")
    print("=" * 65)

if __name__ == "__main__":
    run_simulation()