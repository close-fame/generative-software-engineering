"""事务办理（Lab1 能力三）：可扩展的事务抽象 + 本地模拟事务。

设计要点（课程"保守"原则）：
- 提交前必须展示关键字段与后果，由用户明确确认。
- 退课/撤销等操作尤其不能自动决定。
"""
from dataclasses import dataclass, field
from pathlib import Path

from assistant.core import config


@dataclass
class Transaction:
    name: str
    fields: dict = field(default_factory=dict)   # 表单字段 -> 值
    consequences: str = ""                        # 提交后果说明
    submitted: bool = False

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "fields": self.fields,
            "consequences": self.consequences,
            "submitted": self.submitted,
        }


class TransactionService:
    """事务注册与执行。真实环境可替换为 ehall 等实际接口，这里用本地模拟。"""

    def __init__(self):
        self.txn_file = config.data_dir() / "memory" / "transactions.json"
        self.txns: list[Transaction] = []

    def prepare(self, name: str, fields: dict, consequences: str) -> Transaction:
        """准备事务材料并填好表单，返回待确认的事务（未提交）。"""
        t = Transaction(name=name, fields=fields, consequences=consequences)
        self.txns.append(t)
        self._save()
        return t

    def confirm(self, index: int) -> Transaction:
        """用户确认后提交。返回提交结果。"""
        t = self.txns[index]
        t.submitted = True
        self._save()
        return t

    def cancel(self, index: int):
        """撤销未提交的事务。"""
        self.txns.pop(index)
        self._save()

    def _save(self):
        self.txn_file.parent.mkdir(parents=True, exist_ok=True)
        import json
        self.txn_file.write_text(
            json.dumps([t.to_dict() for t in self.txns], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


# 一个示例事务：模拟"办事大厅"里的材料准备
def example_affair():
    return {
        "name": "课程替代申请",
        "fields": {
            "学生": "你",
            "原课程": "高等数学 A（5 学分）",
            "替代课程": "高等数学 B（4 学分）+ 桥接课（1 学分）",
            "申请理由": "转专业补修",
        },
        "consequences": "提交后将进入审批流程，替代关系经教务处确认后生效；一旦批准，原课程成绩不再单独计入学分。",
    }
