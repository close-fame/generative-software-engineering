"""Lab2：Deeper Research —— 用「算力换智力」。

核心思路：把 problem solving 建模成搜索问题。
- 广度（breadth）：从同一状态尝试多个不同方向。
- 深度（depth）：对有希望的方向多轮「求解→检查→修改」。
- 保留历史较优版本，记录 token 消耗。
"""
from assistant.core import config
from assistant.core.llm import LLM


class DeepResearch:
    """基于 effort 的多轮求解 + 检查 + 修改循环。"""

    def __init__(self):
        self.llm = LLM()

    def solve(self, problem: str, effort: str = "normal") -> dict:
        ecfg = config.effort_cfg(effort)
        rounds = ecfg["max_rounds"]
        max_tokens = ecfg["max_tokens"]

        history = []
        total_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

        # 第一步：直接求解
        answer, u = self.llm.chat(user=problem, max_tokens=max_tokens)
        self._acc(total_usage, u)
        history.append({"stage": "solve", "answer": answer})
        best = answer

        # 广度：给出多个可探索的方向（high-level prompt）
        if effort in ("normal", "high"):
            directions = self._brainstorm(problem, answer)
            history.append({"stage": "directions", "content": directions})

        # 深度：对当前最优解多轮「检查→修改」
        for i in range(rounds - 1):
            check_prompt = (
                f"原问题：{problem}\n\n当前答案：\n{answer}\n\n"
                "请做深度检查：证据是否可靠？结论是否有漏洞？有没有更好的方向？"
                "给出改进后的完整答案（若无需改进，回复『无需修改』）。"
            )
            revised, u2 = self.llm.chat(user=check_prompt, max_tokens=max_tokens)
            self._acc(total_usage, u2)
            if revised.strip() != "无需修改":
                best = revised
                answer = revised
                history.append({"stage": f"revise_{i}", "answer": revised})
            else:
                history.append({"stage": f"revise_{i}", "no_change": True})
                break

        return {
            "answer": best,
            "history": history,
            "usage": total_usage,
            "effort": effort,
        }

    def _brainstorm(self, problem: str, answer: str) -> list[str]:
        """广度采样：让模型提出几个能改变搜索走向的方向。"""
        prompt = (
            f"问题：{problem}\n当前有一个答案，但可能不是最优。\n"
            "请列出 3 个可能改变思考方向的高层思路（例如：找最可疑的一步、"
            "寻找支持相反结论的资料、换一种方法）。每条一句话。"
        )
        text, _ = self.llm.chat(user=prompt, max_tokens=500)
        lines = [l.strip("- ").strip() for l in text.splitlines() if l.strip()]
        return lines[:3]

    @staticmethod
    def _acc(total: dict, u: dict):
        for k in total:
            total[k] += u.get(k, 0)
