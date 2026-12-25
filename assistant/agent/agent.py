"""Agent 核心引擎：自主规划 + 工具调用循环（agentic loop）。

这是把「问答助手」升级成「Agent」的关键：
- 用户只给一个目标，Agent 自己决定：查记忆？办事务？还是问用户确认？
- 每一轮：模型输出 tool_call → 执行工具 → 把结果回填 → 模型继续，直到调用 final_answer 收尾。
- 全程记录 trajectory，供 Lab4 自改进使用。

课程对应：harness（驾驭器）+ 工具 + 反馈闭环。Intent 由用户给，Agent 负责把它拆成
一系列可执行的 Spec 与 Impl 动作。
"""
import json
import time

from assistant.core import config
from assistant.core.llm import LLM
from assistant.agent.tools import ToolRegistry
from assistant.agent.trajectory import TrajectoryLog


class Agent:
    def __init__(self, max_rounds: int = 8):
        self.llm = LLM()
        self.tools = ToolRegistry()
        self.traj = TrajectoryLog()
        self.max_rounds = max_rounds
        self.system_prompt = self._load_system_prompt()

    def _load_system_prompt(self) -> str:
        p = config.data_dir() / "memory" / "system_prompt.md"
        base = ""
        if p.exists():
            base = p.read_text(encoding="utf-8")
        else:
            base = "你是用户的个人助手，帮助他处理工作、学习和日常事务。回答简洁、直接、有用。"

        # 加载 Lab4 自改进沉淀的规则（形成闭环：改进的规则下次生效）
        skills = self._load_skills()
        if skills:
            base += "\n\n以下是你从过往工作中总结、需要遵守的自改进规则：\n" + skills

        return (
            base
            + "\n\n你有以下工具可用，请自主判断每一步该调用哪个工具：\n"
            "- search_db：需要了解用户的习惯/偏好/背景时，先检索个人数据库。\n"
            "- add_note：用户提供了值得记住的新信息时，主动记录。\n"
            "- prepare_transaction：用户要办事务时，准备材料（提交前必须经用户确认）。\n"
            "- web_search：需要个人数据库之外的实时信息、事实、新闻时，联网搜索。\n"
            "- final_answer：完成任务、或需要向用户询问/确认时，用它输出最终回复。\n\n"
            "行为准则：\n"
            "1. 先检索再回答：涉及用户个人信息时，先用 search_db 拿到依据；涉及外部实时信息时用 web_search。\n"
            "2. 外部动作要谨慎：准备事务后，绝不能擅自提交，必须停下来问用户确认。\n"
            "3. 逐步推进：每轮只调用一个工具，观察结果后再决定下一步。\n"
            "4. 完成或需要用户输入时，务必调用 final_answer 收尾。"
        )

    def _load_skills(self) -> str:
        """加载 Lab4 沉淀的自改进规则。"""
        skills_dir = config.data_dir() / "memory" / "skills"
        if not skills_dir.exists():
            return ""
        parts = []
        for f in skills_dir.glob("*.md"):
            parts.append(f.read_text(encoding="utf-8"))
        return "\n\n".join(parts)

    def run(self, goal: str, effort: str = "normal") -> dict:
        """执行完整 agentic loop。返回 {answer, rounds, steps, usage}。"""
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": goal},
        ]
        steps = []
        total_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        final_answer = None
        start = time.time()

        for rnd in range(self.max_rounds):
            content, tool_name, tool_args, usage = self.llm.chat_with_tools(
                messages=messages,
                tools=self.tools.schemas(),
                max_tokens=config.effort_cfg(effort)["max_tokens"],
            )
            for k in total_usage:
                total_usage[k] += usage.get(k, 0)

            if tool_name is None:
                # 模型没调工具直接回复了，视为最终答案
                final_answer = content
                steps.append({"round": rnd + 1, "tool": "final_answer", "args": None, "result": content})
                break

            # 执行工具
            args = {}
            if tool_args:
                try:
                    args = json.loads(tool_args)
                except json.JSONDecodeError:
                    args = {}
            result = self.tools.call(tool_name, args)
            steps.append({"round": rnd + 1, "tool": tool_name, "args": args, "result": result})

            # 把工具调用与结果回填给模型
            messages.append(
                {
                    "role": "assistant",
                    "content": content,
                    "tool_calls": [
                        {
                            "id": f"call_{rnd}",
                            "type": "function",
                            "function": {"name": tool_name, "arguments": tool_args or "{}"},
                        }
                    ],
                }
            )
            messages.append(
                {"role": "tool", "tool_call_id": f"call_{rnd}", "content": result}
            )

            # 若调用了 final_answer，收尾
            if tool_name == "final_answer":
                final_answer = result
                break

        if final_answer is None:
            final_answer = "（达到最大轮数，任务未完成。请再给我更具体的目标或确认。）"

        # 记录完整轨迹
        self.traj.log(
            "agent_run",
            {
                "goal": goal,
                "effort": effort,
                "rounds": len(steps),
                "steps": steps,
                "total_tokens": total_usage["total_tokens"],
                "elapsed": round(time.time() - start, 2),
            },
        )

        return {
            "answer": final_answer,
            "rounds": len(steps),
            "steps": steps,
            "usage": total_usage,
        }
