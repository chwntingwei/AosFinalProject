import json
import os
from typing import Dict, Any

WEIGHT_FILE = "rl_weights.json"

DEFAULT_WEIGHTS = {
    "jam_penalty_mult": 1.0,       # 塞車懲罰倍率（越高越積極避塞）
    "reroute_threshold_sec": 60.0, # 省下幾秒才觸發自動改道
    "early_parking_km": 1.5,       # 塞車時提早幾公里顯示停車位
    "detour_tolerance": 1.0,       # 中途買飲料/停靠的繞路容忍度
    "total_episodes": 0,
    "success_count": 0
}

class OnlineRouteRLTrainer:
    def __init__(self, lr: float = 0.08):
        self.lr = lr
        self.state = self._load()

    def _load(self) -> Dict[str, Any]:
        if os.path.exists(WEIGHT_FILE):
            try:
                with open(WEIGHT_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return dict(DEFAULT_WEIGHTS)

    def _save(self):
        with open(WEIGHT_FILE, "w", encoding="utf-8") as f:
            json.dump(self.state, f, ensure_ascii=False, indent=2)

    def record_feedback(self, success: bool, features: Dict[str, float]) -> Dict[str, Any]:
        """
        Contextual Bandit / 線上權重更新：
        success=True  -> reward = +1.0（強化本次決策方向）
        success=False -> reward = -1.0（修正本次決策參數）
        """
        reward = 1.0 if success else -1.0
        self.state["total_episodes"] += 1
        if success:
            self.state["success_count"] += 1

        # 若本次有觸發塞車改道：成功則維持/微調，失敗則提高避塞懲罰並降低改道門檻
        if features.get("had_jam_reroute", 0) > 0:
            if success:
                self.state["jam_penalty_mult"] = min(3.0, round(self.state["jam_penalty_mult"] + self.lr * 0.2, 3))
            else:
                self.state["jam_penalty_mult"] = min(3.0, round(self.state["jam_penalty_mult"] + self.lr * 0.8, 3))
                self.state["reroute_threshold_sec"] = max(20.0, round(self.state["reroute_threshold_sec"] - 5.0, 1))

        # 若本次有觸發提早找車位：失敗代表太晚找，自動把距離拉更遠（上限 2.5 公里）
        if features.get("had_early_parking", 0) > 0:
            delta = -0.05 if success else 0.20
            self.state["early_parking_km"] = max(0.8, min(2.5, round(self.state["early_parking_km"] + delta, 2)))

        # 若本次有中途停靠買飲料：依回饋微調繞路容忍度
        if features.get("had_detour", 0) > 0:
            self.state["detour_tolerance"] = max(0.5, min(2.0, round(self.state["detour_tolerance"] + reward * self.lr, 3)))

        self._save()
        return {
            "reward": reward,
            "win_rate": round(self.state["success_count"] / max(1, self.state["total_episodes"]) * 100, 1),
            "updated_weights": self.state
        }