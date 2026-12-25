"""Agent 编排层：串起个人数据库、邮箱、事务、effort、对齐、自改进。

这是整个系统的中枢，对应课程里的 harness 角色。
"""
import time
from pathlib import Path

from assistant.core import config
from assistant.core.llm import LLM
from assistant.db.personal_db import PersonalDB
from assistant.mail.mail_client import MailClient
from assistant.agent.transactions import TransactionService
from assistant.agent.trajectory import TrajectoryLog


class Assistant:
    def __init__(self):
        self.llm = LLM()
        self.db = PersonalDB()
        self.mail = MailClient()
        self.txn = TransactionService()
        self.traj = TrajectoryLog()
        self.system_prompt = self._load_system_prompt()

    def _load_system_prompt(self) -> str:
        """加载 Lab3 蒸馏出的 system prompt（如无则用默认）。"""
        p = config.data_dir() / "memory" / "system_prompt.md"
        if p.exists():
            return p.read_text(encoding="utf-8")
        return (
            "你是用户的个人助手，帮助他处理工作、学习和日常事务。"
            "回答要简洁、直接、有用。做外部动作（发信、提交事务）前必须先请用户确认。"
        )

    # ---------- 核心问答（带 effort）----------
    def ask(self, question: str, effort: str = "normal", use_db: bool = True) -> dict:
        """回答问题。effort 控制算力换智力（Lab2）。"""
        # 先从个人数据库检索原文依据
        ctx = ""
        if use_db:
            ctx = self.db.retrieve(question)

        system = self.system_prompt
        if ctx and ctx != "（数据库中没有找到相关资料）":
            system += "\n\n以下是个人数据库检索到的相关资料，回答时请引用并定位到原文：\n" + ctx

        ecfg = config.effort_cfg(effort)
        rounds = ecfg["max_rounds"]
        max_tokens = ecfg["max_tokens"]

        # Lab2：低 effort 直接答；高 effort 走 求解→检查→修改 循环
        answer, usage = self.llm.chat(user=question, system=system, max_tokens=max_tokens)
        total_usage = usage.copy()

        if rounds > 1:
            for _ in range(rounds - 1):
                check_prompt = (
                    f"这是你对问题『{question}』的回答：\n{answer}\n\n"
                    "请检查这份回答：事实是否准确？有没有遗漏？逻辑是否通顺？"
                    "如果发现问题，请直接给出改进后的完整回答（不要输出检查过程，只输出最终答案）；"
                    "如果已经很好，只回复四个字：无需修改。"
                )
                revised, u2 = self.llm.chat(user=check_prompt, system=system, max_tokens=max_tokens)
                total_usage["prompt_tokens"] += u2.get("prompt_tokens", 0)
                total_usage["completion_tokens"] += u2.get("completion_tokens", 0)
                total_usage["total_tokens"] += u2.get("total_tokens", 0)
                if revised.strip().startswith("无需修改"):
                    break
                answer = revised

        self.traj.log("ask", {"question": question, "effort": effort, "answer_len": len(answer)})
        return {"answer": answer, "usage": total_usage, "effort": effort, "sources": ctx}

    # ---------- 能力组合流程（Lab1 能力五）----------
    def process_incoming_mail(self) -> dict:
        """收到新邮件 -> 检索个人资料 -> 拟回复草稿 -> 等用户确认。

        这是一个完整的跨能力组合流程。
        """
        new_mails = self.mail.fetch_new()
        results = []
        for m in new_mails:
            ctx = self.db.retrieve(m["subject"] + " " + m["sender"])
            prompt = (
                f"收到一封邮件，来自 {m['sender']}，主题《{m['subject']}》，内容：\n{m['body']}\n\n"
                f"结合以下个人资料：\n{ctx}\n\n"
                "请拟一封回复草稿（用第一人称，符合用户语气）。"
            )
            draft, usage = self.llm.chat(user=prompt, system=self.system_prompt)
            results.append({
                "uid": m["uid"],
                "sender": m["sender"],
                "subject": m["subject"],
                "draft": draft,
            })
            self.traj.log("draft_mail", {"sender": m["sender"], "subject": m["subject"]})
        return {"drafts": results}

    def confirm_send(self, uid: str, to: str, subject: str, body: str) -> bool:
        """用户确认后发送邮件，并标记已处理。"""
        ok = self.mail.send(to, subject, body)
        if ok:
            self.mail.mark_seen(uid)
            self.traj.log("send_mail", {"to": to, "subject": subject})
        return ok
