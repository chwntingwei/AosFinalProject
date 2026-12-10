import random
import io
from typing import Dict, List

try:
    import edge_tts
    HAS_EDGE_TTS = True
except ImportError:
    HAS_EDGE_TTS = False

ROAST_SCRIPTS: Dict[str, List[str]] = {
    "speed_cam": [
        "前方 {dist} 公尺有國家級攝影師，速限 {limit}。如果你今天特別想贊助國庫，油門可以繼續催下去。",
        "前面 {dist} 公尺有測速照相，速限 {limit}。你的荷包已經夠瘦了，右手稍微冷靜一下。",
        "警告，前方 {dist} 公尺準備拍照，速限 {limit}。一張罰單夠你喝三十杯手搖飲，自己看著辦。",
        "前方 {dist} 公尺有固定測速，速限 {limit}。不要考驗警政署的快門速度，你跑不贏的。",
        "注意，前方 {dist} 公尺有測速，速限 {limit}。減速不會讓你晚到，但超速會讓你月底吃土。"
    ],
    "jam_reroute": [
        "前面已經紅到發紫了，我直接幫你切去別條路，省了 {saved} 秒。不用謝，照著騎就對了。",
        "前方大塞車，繼續直走你大概會在原地跨年。已自動幫你換路線，省下 {saved} 秒。",
        "偵測到前方動彈不得，已經幫你重新算好更快的路，少等 {saved} 秒。"
    ],
    "parking_jam": [
        "目的地周邊塞爆了，連機車都鑽不進去。我在 {dist} 公尺外幫你找好空位了，不想卡死就早點停。",
        "前面明顯有大型活動在塞車，已提前在 {dist} 公尺外鎖定車位，建議直接停外圍走過去。",
        "核心區已經滿到溢出來了，我在 {dist} 公尺外找到每小時 {price} 的車位，現在去搶還來得及。"
    ],
    "evtol_mountain": [
        "警告，前方有座山，而且它顯然沒有要讓路的意思。立刻拔升 {climb} 公尺。",
        "高度不夠，前面是山壁不是海綿，馬上拉高 {climb} 公尺，除非你想上明天新聞頭條。",
        "地形防撞警報，前方山峰高於目前航道，請立即拉升 {climb} 公尺。"
    ],
    "evtol_ocean": [
        "提醒一下，下面都是海水，這台車沒有潛水艇功能，立刻保持水平並拉升高度。",
        "你離海面太近了，除非你想直接去抓魚，不然現在馬上拉高。"
    ]
}

def pick_roast_line(event_type: str, **kwargs) -> str:
    templates = ROAST_SCRIPTS.get(event_type, ["系統提醒，請注意前方路況。"])
    line = random.choice(templates)
    try:
        return line.format(**kwargs)
    except KeyError:
        return line

async def synthesize_mp3_bytes(text: str, voice: str = "zh-TW-YunJheNeural") -> bytes:
    """使用微軟神經網路台灣男聲合成語音 MP3（語調自然、免 API Key）"""
    if not HAS_EDGE_TTS:
        return b""
    communicate = edge_tts.Communicate(text, voice, rate="+8%")
    buf = io.BytesIO()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            buf.write(chunk["data"])
    return buf.getvalue()