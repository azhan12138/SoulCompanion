"""LLM provider interfaces and implementations."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Protocol

from soulcompanion.errors import DependencyError, ProviderError


@dataclass(frozen=True)
class ChatMessage:
    """Simple chat message container."""

    role: str
    content: str


class ChatProvider(Protocol):
    """Chat provider protocol."""

    def complete(self, messages: list[ChatMessage], temperature: float) -> str:
        """Generate assistant response text."""


def _remove_surrogates(text: str) -> str:
    return text.encode("utf-8", errors="ignore").decode("utf-8")


class MockProvider:
    """Local mock provider for development without external API."""

    def complete(self, messages: list[ChatMessage], temperature: float) -> str:
        user_text = ""
        for message in reversed(messages):
            if message.role == "user":
                user_text = self._extract_current_user_input(message.content)
                break
        if any(token in user_text for token in ("累", "焦虑", "压力", "难受", "烦")):
            return "我在呢，听起来你真的撑了一段时间。先把肩膀放松一下，我们可以慢慢把这件事拆小。"
        if any(token in user_text for token in ("开心", "顺利", "喜欢", "期待")):
            return "真好呀，听到这个我也跟着开心起来。你可以多跟我讲一点，我想记住这份开心。"
        if any(token in user_text for token in ("谢谢", "陪我", "陪你")):
            return "不用谢，我会在这里陪着你。你想继续说，或者只是安静待一会儿，都可以。"
        return "我在呢。你刚刚说的我听到了，如果你愿意，我可以继续陪你把这件事聊完。"

    def _extract_current_user_input(self, prompt: str) -> str:
        match = re.search(r"当前用户输入:\s*(.*)\s*$", prompt, re.S)
        if match:
            return match.group(1).strip()
        return prompt.strip()


class OpenAICompatibleProvider:
    """OpenAI-compatible provider using langchain-openai."""

    def __init__(self, api_key: str, model_name: str, base_url: str | None = None) -> None:
        self._api_key = api_key
        self._model_name = model_name
        self._base_url = base_url

    def complete(self, messages: list[ChatMessage], temperature: float) -> str:
        try:
            from langchain_openai import ChatOpenAI
        except ModuleNotFoundError as exc:  # pragma: no cover - runtime dependency
            raise DependencyError(
                "Missing dependency 'langchain-openai'. Install project dependencies first."
            ) from exc

        try:
            model = ChatOpenAI(
                api_key=self._api_key,
                model=self._model_name,
                base_url=self._base_url,
                temperature=temperature,
            )
            lc_messages = []
            for msg in messages:
                if msg.role == "system":
                    lc_messages.append(("system", _remove_surrogates(msg.content)))
                elif msg.role == "assistant":
                    lc_messages.append(("ai", _remove_surrogates(msg.content)))
                else:
                    lc_messages.append(("human", _remove_surrogates(msg.content)))
            response = model.invoke(lc_messages)
            if not isinstance(response.content, str):
                raise ProviderError("Provider returned non-text content.")
            return response.content
        except ProviderError:
            raise
        except Exception as exc:  # pragma: no cover - external runtime errors
            # Provide actionable guidance for common proxy-related ImportError (socksio)
            msg = str(exc)
            if "socksio" in msg or "SOCKS" in msg or "socks" in msg:
                raise ProviderError(
                    "Provider request failed due to missing SOCKS support for HTTP/SOCKS proxy. "
                    "If you use a SOCKS proxy, install the socks extra: 'pip install \"httpx[socks]\"' "
                    "or install socksio directly: 'pip install socksio'. "
                    "If you do not intend to use a proxy, unset HTTP_PROXY/HTTPS_PROXY/ALL_PROXY environment variables."
                ) from exc
            raise ProviderError(f"Provider request failed: {exc}") from exc

