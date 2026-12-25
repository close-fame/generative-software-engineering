"""工作轨迹记录（trajectory）：Lab4 自改进的数据来源。

记录每一次操作，让助手能从历史里找到"值得改进的地方"。
"""
import json
import time
from pathlib import Path

from assistant.core import config


class TrajectoryLog:
    def __init__(self):
        self.dir = config.data_dir() / "trajectory"
        self.dir.mkdir(parents=True, exist_ok=True)

    def log(self, action: str, detail: dict):
        """追加一条轨迹记录。按天归档。"""
        day = time.strftime("%Y-%m-%d")
        f = self.dir / f"{day}.jsonl"
        rec = {"ts": time.time(), "action": action, **detail}
        with open(f, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def recent(self, days: int = 7, limit: int = 200) -> list[dict]:
        """读取最近若干天的轨迹。"""
        out = []
        for f in sorted(self.dir.glob("*.jsonl"), reverse=True):
            if len(out) >= limit:
                break
            for line in reversed(f.read_text(encoding="utf-8").splitlines()):
                if line.strip():
                    out.append(json.loads(line))
                    if len(out) >= limit:
                        break
        return out
