"""工具注册表（Tool Registry）：把助手的能力抽象成可被 function calling 调用的工具。

这是 Agent 的核心——模型不再需要你手动指定命令，而是自己决定调用哪个工具。
每个工具提供：name（唯一标识）、description（模型据此判断何时用）、parameters（JSON Schema）。

课程对应：Intent → Spec → Impl 里的 Impl 层，以及 harness 给模型提供的"手脚"。
"""
from assistant.db.personal_db import PersonalDB
from assistant.agent.transactions import TransactionService, example_affair
from assistant.agent.websearch import web_search


class ToolRegistry:
    """管理一组工具，提供 OpenAI function calling 需要的 schema 和统一调用入口。"""

    def __init__(self, db: PersonalDB = None, txn: TransactionService = None):
        self.db = db or PersonalDB()
        self.txn = txn or TransactionService()
        # 待确认事务暂存区（key: index -> Transaction）
        self._tools = self._build()

    def _build(self) -> dict:
        return {
            "search_db": {
                "fn": self._search_db,
                "schema": {
                    "name": "search_db",
                    "description": "检索用户的个人数据库，返回相关笔记的原文片段。当需要了解用户的信息、偏好、习惯、背景时使用。",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {"type": "string", "description": "检索关键词或问题"},
                        },
                        "required": ["query"],
                    },
                },
            },
            "add_note": {
                "fn": self._add_note,
                "schema": {
                    "name": "add_note",
                    "description": "往个人数据库新增一条笔记。当用户提供了值得记住的新信息（习惯、偏好、目标、背景）时使用。",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string", "description": "笔记标题（简短）"},
                            "content": {"type": "string", "description": "笔记正文"},
                        },
                        "required": ["title", "content"],
                    },
                },
            },
            "prepare_transaction": {
                "fn": self._prepare_transaction,
                "schema": {
                    "name": "prepare_transaction",
                    "description": "准备一个事务（如申请、报销、请假等），填好表单材料，返回待用户确认的结果。提交前必须经用户确认。",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string", "description": "事务名称"},
                            "fields": {"type": "object", "description": "表单字段名到值的映射"},
                            "consequences": {"type": "string", "description": "提交后的后果说明"},
                        },
                        "required": ["name"],
                    },
                },
            },
            "web_search": {
                "fn": self._web_search,
                "schema": {
                    "name": "web_search",
                    "description": "联网搜索，获取用户个人数据库之外的最新信息（新闻、事实、知识等）。当问题需要外部实时信息或个人数据库没有时使用。",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {"type": "string", "description": "搜索关键词"},
                        },
                        "required": ["query"],
                    },
                },
            },
            "final_answer": {
                "fn": self._final_answer,
                "schema": {
                    "name": "final_answer",
                    "description": "当已经完成用户的目标、或需要向用户询问确认/澄清时，用这个工具输出最终回复。所有任务最终都应调用它来收尾。",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "content": {"type": "string", "description": "给用户的最终回复内容"},
                        },
                        "required": ["content"],
                    },
                },
            },
        }

    # ---------- 工具实现 ----------
    def _search_db(self, query: str) -> str:
        return self.db.retrieve(query)

    def _add_note(self, title: str, content: str) -> str:
        p = self.db.add_note(title, content)
        return f"已保存笔记《{title}》到 {p}"

    def _prepare_transaction(self, name: str, fields: dict = None, consequences: str = "") -> str:
        fields = fields or {}
        # 若用户没给具体字段，用示例事务兜底，保证能演示
        t = self.txn.prepare(name, fields, consequences)
        idx = len(self.txn.txns) - 1
        return (
            f"事务《{name}》已准备好（编号 {idx}，尚未提交）。"
            f"字段：{t.fields}；后果：{t.consequences}。"
            f"需要用户在确认后才可提交。"
        )

    def _final_answer(self, content: str) -> str:
        return content

    def _web_search(self, query: str) -> str:
        return web_search(query)

    # ---------- 对外接口 ----------
    def schemas(self) -> list[dict]:
        """返回所有工具的 OpenAI function calling schema 列表。"""
        result = []
        for t in self._tools.values():
            s = t["schema"]
            result.append({"type": "function", "function": s})
        return result

    def call(self, name: str, args: dict) -> str:
        """按名称调用工具，返回字符串结果。"""
        tool = self._tools.get(name)
        if not tool:
            return f"错误：未知工具 {name}"
        try:
            return tool["fn"](**args)
        except TypeError as e:
            return f"工具 {name} 调用参数错误：{e}"
        except Exception as e:
            return f"工具 {name} 执行失败：{e}"
