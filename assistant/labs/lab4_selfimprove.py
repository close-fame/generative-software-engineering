"""Lab4：递归自改进（RSI）—— 从工作轨迹里找改进点，落地为 skill/规则。

核心：让助手读自己的 trajectory，找出「反复踩的坑」或「值得改进的习惯」，
产出一条可落地的改进规则，存进 skills 目录，下次执行时加载。
"""
import time
from pathlib import Path

from assistant.core import config
from assistant.core.llm import LLM
from assistant.agent.trajectory import TrajectoryLog


class SelfImprove:
    def __init__(self):
        self.llm = LLM()
        self.traj = TrajectoryLog()
        self.skills_dir = config.data_dir() / "memory" / "skills"
        self.skills_dir.mkdir(parents=True, exist_ok=True)

    def analyze_and_improve(self) -> dict:
        """分析最近轨迹，产出一条改进规则。"""
        recent = self.traj.recent()
        if not recent:
            return {"error": "没有轨迹记录，先使用助手一段时间再来。"}

        # 汇总轨迹摘要：优先还原 agent_run 的完整步骤链，其余动作做简短摘要
        lines = []
        for r in recent[:50]:
            if r.get("action") == "agent_run":
                steps = r.get("steps", [])
                chain = " -> ".join(
                    f"{s['tool']}" for s in steps
                )
                lines.append(
                    f"[agent] 目标「{r.get('goal','')}」轮数={r.get('rounds')} "
                    f"步骤链: {chain} token={r.get('total_tokens')}"
                )
            else:
                lines.append(f"- {r.get('action','')} {str(r)[:100]}")
        summary = "\n".join(lines)

        prompt = (
            "以下是你作为个人助手最近的工作轨迹（agent 的完整步骤链）：\n\n"
            f"{summary}\n\n"
            "请找出一个『值得改进的地方』：\n"
            "- 有没有绕弯路（先查了再查、或调了不必要的工具）？\n"
            "- 有没有本应先检索个人数据库却直接回答的情况？\n"
            "- 有没有该停下来确认却擅自行动、或反之过度询问？\n"
            "输出格式（严格遵守）：\n"
            "1. 问题：一句话描述\n"
            "2. 改进规则：一条可落地、可迁移的通用规则（不要针对单个案例）\n"
        )
        text, _ = self.llm.chat(user=prompt, max_tokens=800)

        # 存成 skill 文件
        fname = f"skill_{int(time.time())}.md"
        f = self.skills_dir / fname
        f.write_text("# 自改进规则\n\n" + text, encoding="utf-8")
        return {"skill_file": str(f), "content": text}

    def load_skills(self) -> str:
        """加载所有 skill 规则，拼进 system prompt。"""
        parts = []
        for f in self.skills_dir.glob("*.md"):
            parts.append(f.read_text(encoding="utf-8"))
        return "\n\n".join(parts)
