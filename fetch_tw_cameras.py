import csv
import glob
import io
import json
import math
import os
import sys

def twd97_to_wgs84(x: float, y: float):
    """將台灣 TWD97 二度分帶座標轉換為 WGS84 (lat, lon)"""
    a = 6378137.0
    b = 6356752.314245
    lon0 = math.radians(121.0)
    k0 = 0.9999
    dx = 250000.0
    dy = 0.0

    e = math.sqrt(1 - (b ** 2) / (a ** 2))
    e2 = (e ** 2) / (1 - (e ** 2))

    x -= dx
    y -= dy

    M = y / k0
    mu = M / (a * (1.0 - (e ** 2) / 4.0 - 3 * (e ** 4) / 64.0 - 5 * (e ** 6) / 256.0))
    e1 = (1.0 - math.sqrt(1.0 - (e ** 2))) / (1.0 + math.sqrt(1.0 - (e ** 2)))

    J1 = 3 * e1 / 2 - 27 * (e1 ** 3) / 32.0
    J2 = 21 * (e1 ** 2) / 16 - 55 * (e1 ** 4) / 32.0
    J3 = 151 * (e1 ** 3) / 96.0
    J4 = 1097 * (e1 ** 4) / 512.0

    fp = mu + J1 * math.sin(2 * mu) + J2 * math.sin(4 * mu) + J3 * math.sin(6 * mu) + J4 * math.sin(8 * mu)

    C1 = e2 * (math.cos(fp) ** 2)
    T1 = math.tan(fp) ** 2
    R1 = a * (1 - (e ** 2)) / ((1 - (e ** 2) * (math.sin(fp) ** 2)) ** 1.5)
    N1 = a / math.sqrt(1 - (e ** 2) * (math.sin(fp) ** 2))
    D = x / (N1 * k0)

    Q1 = N1 * math.tan(fp) / R1
    Q2 = (D ** 2) / 2.0
    Q3 = (5 + 3 * T1 + 10 * C1 - 4 * (C1 ** 2) - 9 * e2) * (D ** 4) / 24.0
    Q4 = (61 + 90 * T1 + 298 * C1 + 45 * (T1 ** 2) - 3 * (C1 ** 2) - 252 * e2) * (D ** 6) / 720.0
    lat = fp - Q1 * (Q2 - Q3 + Q4)

    Q5 = D
    Q6 = (1 + 2 * T1 + C1) * (D ** 3) / 6.0
    Q7 = (5 - 2 * C1 + 28 * T1 - 3 * (C1 ** 2) + 8 * e2 + 24 * (T1 ** 2)) * (D ** 5) / 120.0
    lon = lon0 + (Q5 - Q6 + Q7) / math.cos(fp)

    return round(math.degrees(lat), 6), round(math.degrees(lon), 6)

def find_csv_file() -> str:
    if os.path.exists("tw_cameras_raw.csv"):
        return "tw_cameras_raw.csv"
    csv_files = [f for f in glob.glob("*.csv") if not f.startswith("speed_")]
    if csv_files:
        return csv_files[0]
    downloads = os.path.join(os.path.expanduser("~"), "Downloads")
    dl_csvs = sorted(glob.glob(os.path.join(downloads, "*.csv")), key=os.path.getmtime, reverse=True)
    if dl_csvs:
        return dl_csvs[0]
    return ""

def parse_csv_file(filepath: str):
    print(f"正在讀取檔案: {filepath}")
    with open(filepath, "rb") as f:
        raw = f.read()

    text = None
    for enc in ("utf-8-sig", "utf-8", "cp950", "big5"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue

    if not text:
        print("❌ 檔案編碼無法解析")
        return

    lines = text.splitlines()
    # 自動尋找包含「經度 / 緯度 / Longitude / X座標 / 設置」的真正表頭列（跳過第一行標題說明）
    header_idx = 0
    for i, line in enumerate(lines[:10]):
        if any(k in line for k in ("經度", "緯度", "Longitude", "Latitude", "設置地址", "地點")):
            header_idx = i
            break

    print(f"偵測到表頭在第 {header_idx + 1} 行: {lines[header_idx][:80]}...")
    reader = csv.DictReader(io.StringIO("\n".join(lines[header_idx:])))

    cameras = []
    seen = set()

    for idx, row in enumerate(reader):
        lat_val, lon_val, limit_val = None, None, 50
        city, district, addr, direction = "", "", "", ""

        for k, v in row.items():
            if not k or v is None:
                continue
            k_clean = k.strip()
            v_clean = str(v).strip()
            if not v_clean:
                continue

            if "緯度" in k_clean or "lat" in k_clean.lower() or k_clean.upper() in ("Y", "TWD97_Y"):
                try:
                    lat_val = float(v_clean)
                except ValueError:
                    pass
            elif "經度" in k_clean or "lon" in k_clean.lower() or k_clean.upper() in ("X", "TWD97_X"):
                try:
                    lon_val = float(v_clean)
                except ValueError:
                    pass
            elif "速限" in k_clean or "限速" in k_clean or "speed" in k_clean.lower():
                try:
                    num = "".join(c for c in v_clean if c.isdigit())
                    if num:
                        limit_val = int(num)
                except ValueError:
                    pass
            elif "縣市" in k_clean:
                city = v_clean
            elif "鄉鎮" in k_clean or "市區" in k_clean:
                district = v_clean
            elif "地址" in k_clean or "地點" in k_clean or "位置" in k_clean:
                addr = v_clean
            elif "方向" in k_clean:
                direction = v_clean

        if lat_val is None or lon_val is None:
            continue

        # 若為 TWD97 二度分帶座標（數值大於 1000），自動轉為 WGS84 經緯度
        if lon_val > 1000 and lat_val > 1000:
            lat_val, lon_val = twd97_to_wgs84(lon_val, lat_val)

        # 過濾合理台灣座標範圍（兼容經緯度誤植顛倒的情況）
        if 118.0 <= lat_val <= 122.5 and 21.5 <= lon_val <= 26.5:
            lat_val, lon_val = lon_val, lat_val

        if not (21.5 <= lat_val <= 26.5 and 118.0 <= lon_val <= 122.5):
            continue

        if limit_val <= 0 or limit_val > 130:
            limit_val = 50

        key = (round(lat_val, 5), round(lon_val, 5))
        if key in seen:
            continue
        seen.add(key)

        road_desc = f"{city}{district}{addr}".strip() or "固定式測速路段"
        if direction:
            road_desc += f" ({direction})"

        cameras.append({
            "id": f"tw_cam_{idx}",
            "lat": round(lat_val, 6),
            "lon": round(lon_val, 6),
            "limit_kmh": limit_val,
            "type": "固定測速",
            "road": road_desc
        })

    with open("speed_cameras.json", "w", encoding="utf-8") as f:
        json.dump(cameras, f, ensure_ascii=False, indent=2)

    print(f"✅ 成功轉換全台灣 {len(cameras)} 支固定式測速照相 -> speed_cameras.json")

if __name__ == "__main__":
    target = find_csv_file()
    if not target:
        print("❌ 找不到 CSV 檔，請確認已將下載的 CSV 放進專案資料夾或 Downloads 資料夾")
    else:
        parse_csv_file(target)