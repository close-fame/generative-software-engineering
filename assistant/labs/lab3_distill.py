"""Lab3：蒸馏你自己 —— 建评测集 + 系统化优化提示词，让 Agent 对齐你的思维方式。

核心：
- 评测集：用 Markdown 记录你的偏好（工作/学习/作息习惯等），每个条目包含
  「任务」和「期望的对齐点」（你希望助手怎么想/怎么答）。
- 蒸馏：让 Agent 在隔离上下文完成评测集里的任务，比对与你期望的差距，
  据此优化 system prompt，反复迭代直到对齐。
"""
from pathlib import Path

from assistant.core import config
from assistant.core.llm import LLM


class Distill:
    def __init__(self):
        self.llm = LLM()
        self.eval_dir = config.data_dir() / "eval"
        self.eval_dir.mkdir(parents=True, exist_ok=True)
        self.prompt_file = config.data_dir() / "memory" / "system_prompt.md"

    # ---------- 评测集 ----------
    def add_eval(self, task: str, expected: str) -> Path:
        """新增一条评测：task 是任务描述，expected 是你期望的对齐点/你的做法。"""
        import time
        name = f"eval_{int(time.time())}.md"
        p = self.eval_dir / name
        p.write_text(f"# 评测条目\n\n## 任务\n{task}\n\n## 你期望的对齐点\n{expected}\n", encoding="utf-8")
        return p

    def load_evals(self) -> list[dict]:
        evals = []
        for f in self.eval_dir.glob("*.md"):
            text = f.read_text(encoding="utf-8")
            task = self._section(text, "## 任务")
            expected = self._section(text, "## 你期望的对齐点")
            if task and expected:
                evals.append({"file": f.name, "task": task, "expected": expected})
        return evals

    @staticmethod
    def _section(text: str, header: str) -> str:
        import re
        m = re.search(re.escape(header) + r"\s*\n(.*?)(?=\n## |\Z)", text, re.S)
        return m.group(1).strip() if m else ""

    # ---------- 蒸馏主循环 ----------
    def distill(self, iterations: int = 2) -> dict:
        """基于评测集优化 system prompt，返回迭代记录。"""
        evals = self.load_evals()
        if not evals:
            return {"error": "评测集为空，请先用 add_eval 添加你的偏好。"}

        current_prompt = (
            self.prompt_file.read_text(encoding="utf-8")
            if self.prompt_file.exists()
            else "你是用户的个人助手。"
        )

        log = []
        for it in range(iterations):
            gaps = []
            for e in evals:
                # 隔离上下文：不用用户的实际输出，只给任务
                ans, _ = self.llm.chat(user=e["task"], system=current_prompt, max_tokens=600)
                gaps.append({"task": e["task"], "assistant": ans, "expected": e["expected"]})

            # 让模型分析差距并改进 prompt
            gap_text = "\n\n".join(
                f"任务：{g['task']}\n助手回答：{g['assistant']}\n你期望的做法：{g['expected']}"
                for g in gaps
            )
            improve_prompt = (
                "以下是你的回答与你期望的『思维方式/做法』之间的差距：\n\n"
                f"{gap_text}\n\n"
                "请据此改进系统提示词（system prompt），让助手下次更符合期望。"
                "注意：不要过度泛化、不要写死具体任务，要提炼出可迁移的通用原则。"
                "直接输出改进后的完整 system prompt 全文。"
            )
            new_prompt, _ = self.llm.chat(user=improve_prompt, max_tokens=1500)
            current_prompt = new_prompt.strip()
            log.append({"iteration": it + 1, "prompt": current_prompt, "gaps": len(gaps)})

        # 落盘
        self.prompt_file.parent.mkdir(parents=True, exist_ok=True)
        self.prompt_file.write_text(current_prompt, encoding="utf-8")
        return {"iterations": log, "final_prompt": current_prompt}
