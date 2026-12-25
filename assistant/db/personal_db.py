"""个人数据库（Lab1 能力一）：Markdown + 目录结构的资料索引与检索。

设计要点：
- 资料是普通 Markdown 文件，可直接用编辑器读写（可观察、可修改）。
- 建立索引，支持全文检索 + 定位原文（返回文件路径 + 匹配片段）。
- 资料变化时重建索引，回答能定位到原文。
"""
import json
import re
import time
from pathlib import Path

from assistant.core import config


class PersonalDB:
    def __init__(self, notes_dir: Path = None):
        self.notes_dir = notes_dir or (config.data_dir() / "notes")
        self.index_file = config.data_dir() / "memory" / "index.json"
        self.notes_dir.mkdir(parents=True, exist_ok=True)

    # ---------- 索引 ----------
    def build_index(self) -> dict:
        """扫描 notes 目录，为每个 .md 文件建立词频索引。"""
        index = {"updated": time.time(), "files": {}}
        for path in self.notes_dir.rglob("*.md"):
            text = path.read_text(encoding="utf-8", errors="ignore")
            words = self._tokenize(text)
            index["files"][str(path)] = {
                "mtime": path.stat().st_mtime,
                "words": words,
                "title": path.stem,
            }
        self.index_file.parent.mkdir(parents=True, exist_ok=True)
        self.index_file.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
        return index

    def _load_index(self) -> dict:
        if not self.index_file.exists():
            return self.build_index()
        try:
            return json.loads(self.index_file.read_text(encoding="utf-8"))
        except Exception:
            return self.build_index()

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        """简单分词：中文字符单字 + 英文单词，都转小写。"""
        tokens = re.findall(r"[a-zA-Z0-9_]+|[\u4e00-\u9fff]", text.lower())
        return tokens

    # ---------- 写入 ----------
    def add_note(self, title: str, content: str, tags: list[str] | None = None) -> Path:
        """新增或覆盖一篇笔记。title 作为文件名。"""
        safe = re.sub(r"[\\/:*?\"<>|]", "_", title)
        path = self.notes_dir / f"{safe}.md"
        header = f"# {title}\n\n"
        if tags:
            header += "标签: " + ", ".join(tags) + "\n\n"
        path.write_text(header + content, encoding="utf-8")
        self.build_index()
        return path

    # ---------- 检索 ----------
    def search(self, query: str, top_k: int = 5) -> list[dict]:
        """全文检索，返回 [{path, title, score, snippet}]，按相关度排序。"""
        index = self._load_index()
        qwords = self._tokenize(query)
        if not qwords:
            return []
        results = []
        for path, meta in index["files"].items():
            score = 0
            words = meta["words"]
            for w in qwords:
                score += words.count(w)  # 简单词频命中
            if score > 0:
                results.append({"path": path, "title": meta["title"], "score": score})
        results.sort(key=lambda x: -x["score"])
        for r in results[:top_k]:
            r["snippet"] = self._snippet(r["path"], query)
        return results[:top_k]

    def _snippet(self, path: str, query: str, width: int = 80) -> str:
        """定位原文：返回包含查询词的上下文片段。"""
        text = Path(path).read_text(encoding="utf-8", errors="ignore")
        qwords = [w for w in self._tokenize(query) if len(w) > 1]
        for w in qwords:
            idx = text.lower().find(w.lower())
            if idx >= 0:
                start = max(0, idx - width // 2)
                end = min(len(text), idx + width // 2)
                return text[start:end].replace("\n", " ").strip()
        return text[:width].replace("\n", " ").strip()

    # ---------- 回答（结合 LLM 时提供原文依据）----------
    def retrieve(self, query: str, top_k: int = 3) -> str:
        """检索并拼出『原文依据』文本，供 LLM 回答时引用。"""
        hits = self.search(query, top_k=top_k)
        if not hits:
            return "（数据库中没有找到相关资料）"
        parts = []
        for h in hits:
            parts.append(f"[{h['title']}] ({h['path']})\n  {h['snippet']}")
        return "\n".join(parts)
