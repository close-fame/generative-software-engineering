"""联网搜索工具：让 Agent 能搜数据库之外的新问题。

实现：Bing 搜索 HTML 端点（免费、无需 API key，且在当前网络环境下可用）。
返回搜索结果摘要，供 Agent 引用。
"""
import re
from html import unescape
from urllib.parse import quote

import urllib.request


def web_search(query: str, max_results: int = 5) -> str:
    """执行一次联网搜索，返回纯文本摘要（标题 + 摘要 + 链接）。

    失败时返回错误提示字符串，不抛异常（保证 Agent 循环健壮）。
    """
    if not query or not query.strip():
        return "错误：搜索词为空。"

    url = "https://www.bing.com/search?q=" + quote(query)
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
            )
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
    except Exception as e:
        return f"搜索失败：{e}"

    results = _parse_bing(html, max_results)
    if not results:
        return "（未搜索到结果，可能是网络问题或关键词过于冷门，可换关键词重试）"

    parts = [f"联网搜索「{query}」的结果："]
    for i, r in enumerate(results, 1):
        parts.append(f"{i}. {r['title']}\n   摘要：{r['snippet']}\n   链接：{r['url']}")
    return "\n\n".join(parts)


def _parse_bing(html: str, max_results: int) -> list[dict]:
    """从 Bing HTML 结果页抽取标题/摘要/链接。

    Bing 结果结构：<li class="b_algo"> 内含 <h2><a href="...">标题</a></h2>
    和 <p>摘要</p>（或 class="b_caption"）。
    """
    results = []
    # 按 b_algo 块切分，每个块一个结果
    blocks = re.split(r'<li class="b_algo"', html)[1:]

    for block in blocks:
        if len(results) >= max_results:
            break
        # 标题 + 链接
        m_title = re.search(r'<h2[^>]*><a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', block, re.S)
        if not m_title:
            continue
        url = m_title.group(1)
        title = unescape(re.sub(r"<[^>]+>", "", m_title.group(2))).strip()

        # 摘要
        snippet = ""
        m_snip = re.search(r'<p[^>]*>(.*?)</p>', block, re.S)
        if not m_snip:
            m_snip = re.search(r'class="b_caption"[^>]*>.*?<p[^>]*>(.*?)</p>', block, re.S)
        if m_snip:
            snippet = unescape(re.sub(r"<[^>]+>", "", m_snip.group(1))).strip()
            snippet = snippet.replace("阅读更多", "").strip()

        results.append({"title": title, "snippet": snippet, "url": url})

    return results
