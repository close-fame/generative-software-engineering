"""模型调用层：统一封装 DeepSeek（OpenAI 兼容接口）。

用法：
    from assistant.core.llm import LLM
    llm = LLM()
    reply, usage = llm.chat(system="...", user="...", history=[...])
"""
from typing import Optional

from openai import OpenAI

from assistant.core import config


class LLM:
    def __init__(self):
        self.client = OpenAI(
            api_key=config.get_api_key(),
            base_url=config.model_cfg()["base_url"],
        )
        self.model = config.model_cfg()["model"]

    def chat(
        self,
        user: str,
        system: Optional[str] = None,
        history: Optional[list] = None,
        max_tokens: Optional[int] = None,
    ) -> tuple[str, dict]:
        """返回 (文本回复, usage 信息)。history 为 [{role, content}, ...] 格式。"""
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": user})

        kwargs = {"model": self.model, "messages": messages}
        if max_tokens:
            kwargs["max_tokens"] = max_tokens

        resp = self.client.chat.completions.create(**kwargs)
        text = resp.choices[0].message.content or ""
        usage = {
            "prompt_tokens": getattr(resp.usage, "prompt_tokens", 0),
            "completion_tokens": getattr(resp.usage, "completion_tokens", 0),
            "total_tokens": getattr(resp.usage, "total_tokens", 0),
        }
        return text, usage

    def chat_with_tools(
        self,
        messages: list[dict],
        tools: list[dict],
        max_tokens: Optional[int] = None,
    ) -> tuple[str, Optional[str], Optional[str], dict]:
        """带工具调用的对话。

        返回 (content, tool_name, tool_args_json, usage)。
        若模型选择调用工具，content 可能为空，tool_name 非空；
        若模型直接回复，tool_name 为 None。
        """
        kwargs = {"model": self.model, "messages": messages, "tools": tools}
        if max_tokens:
            kwargs["max_tokens"] = max_tokens

        resp = self.client.chat.completions.create(**kwargs)
        msg = resp.choices[0].message
        content = msg.content or ""
        tool_calls = getattr(msg, "tool_calls", None) or []

        usage = {
            "prompt_tokens": getattr(resp.usage, "prompt_tokens", 0),
            "completion_tokens": getattr(resp.usage, "completion_tokens", 0),
            "total_tokens": getattr(resp.usage, "total_tokens", 0),
        }

        tool_name = None
        tool_args = None
        if tool_calls:
            tc = tool_calls[0]
            tool_name = tc.function.name
            tool_args = tc.function.arguments

        return content, tool_name, tool_args, usage
