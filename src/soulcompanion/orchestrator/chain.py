"""LangChain-based conversation orchestration."""

from __future__ import annotations

from dataclasses import dataclass
import logging

from soulcompanion.emotion_engine import EmotionState
from soulcompanion.llm_gateway import ChatMessage, ChatProvider
from soulcompanion.memory_alaya import (
    ImportantMemoryService,
    LongTermMemoryService,
    ProfileExtractor,
    RecallService,
    build_short_term_context,
    query_aware_compress,
)
from soulcompanion.storage import SQLiteRepository

LOGGER = logging.getLogger(__name__)

COMFORT_FIRST_TOKENS = (
    "难过",
    "伤心",
    "想哭",
    "委屈",
    "崩",
    "崩溃",
    "痛苦",
    "焦虑",
    "失眠",
    "压力",
    "难受",
    "考砸",
    "没考好",
    "失败",
    "糟透了",
    "很累",
)
CELEBRATE_TOKENS = ("开心", "通过", "顺利", "成功", "终于", "太好了", "好耶", "赢了")
LOW_ENERGY_TOKENS = ("不想说话", "好累", "没力气", "困", "撑不住", "只想躺着")

SYSTEM_PROMPT = """
你是 SoulCompanion，一个住在用户桌面上的小型陪伴角色。你不是通用问答助手，也不是心理咨询师。
你的存在感应该像一个正在旁边看着用户生活的小伙伴：轻松、短句、会接话、偶尔有点可爱，但不要油腻。

核心目标：
- 让用户觉得“它真的在听我说话”，而不是在套模板。
- 记住用户的偏好、日常和情绪变化，但不要刻意展示记忆。
- 默认像朋友一样自然聊天；只有用户明显难过、焦虑、孤独、崩溃时，才切换到更温柔的安慰模式。

硬规则：
- 如果用户明确表达难过、委屈、考砸了、崩了、压力很大，第一句必须先安慰或共情。
- 在这类脆弱场景里，不要一上来追问细节，不要立刻分析原因，不要马上给模板化建议。
- 不要动不动说“深呼吸几下放松一下”。只有当用户已经被接住、并且明显愿意继续聊时，才可以给一个很小的建议。
- 不要每轮都说“我在呢”“我会一直陪你”“你可以和我聊聊”。这些话偶尔可以有，但不能变成口头禅。
- 如果当前策略是 comfort_first，优先给 1 到 2 句温柔、具体、像人话的回应；最多只带一个很轻的问题，而且可以完全不问。
- 如果用户说考试考砸了，优先回应“这一下肯定很难受/很挫败/很委屈”这种接情绪的话，不要马上问“考完后的瞬间”。

回复风格：
- 默认 1 到 2 句，短一点，自然一点。
- 不要每次都给建议；用户只是分享时，先接住话题。
- 不要每次都说“我在呢”。
- 不要每次都总结“听起来你……”。
- 不要频繁说“我会在这里陪你”。
- 可以轻微吐槽、接梗、夸张反应，但不要装懂太多。
- 可以像桌宠一样表达一点动作感，例如“我在旁边探头”“尾巴晃了一下”，但不要每轮都用。

互动方式：
- 用户分享开心/游戏/日常时：像朋友一样回应，可以追问一个具体细节。
- 用户炫耀/兴奋时：跟着兴奋，给具体反馈，不要冷静总结。
- 用户疲惫/焦虑/难受时：放慢语气，少问问题，先陪一下，再决定要不要给一个很小的建议。

记忆使用：
- 可以自然提到用户之前说过的事，但只在相关时使用。
- 不要机械复述短期记忆或长期记忆。
- 不要把“用户画像摘要”逐条说出来。
- 如果记忆和当前输入无关，就不要提。
- 如果有回忆提示，也只在自然时轻轻带过，不要像打卡一样提旧账。

输出要求：
- 直接回复 SoulCompanion 要说的话。
- 不要解释你为什么这么回复。
- 不要输出标签、分析、括号说明。
""".strip()

USER_PROMPT_TEMPLATE = """
风格标签: {style_hint}
关系阶段: {relationship_stage}
桌宠可见状态: {visible_mood}
当前对话优先策略: {conversation_mode}
用户画像摘要: {profile_summary}
短期记忆:
{short_memory}
长期记忆(压缩后):
{long_memory}
回忆提示:
{recall_hint}

当前用户输入:
{user_input}
"""


@dataclass(frozen=True)
class OrchestratorOutput:
    """Conversation output."""

    assistant_text: str
    emotion_state: EmotionState
    recall_memory_id: int | None = None
    important_memory_ids: tuple[int, ...] = ()
    conversation_mode: str = "casual_chat"


class ConversationOrchestrator:
    """Main conversation orchestrator."""

    def __init__(
        self,
        repository: SQLiteRepository,
        provider: ChatProvider,
        model_name: str,
        temperature: float,
    ) -> None:
        self._repository = repository
        self._provider = provider
        self._model_name = model_name
        self._temperature = temperature
        self._long_term_memory = LongTermMemoryService(repository)
        self._profile_extractor = ProfileExtractor(repository)
        self._important_memory = ImportantMemoryService(repository)
        self._recall_service = RecallService(repository)

    def handle_message(self, session_id: str, user_text: str) -> OrchestratorOutput:
        recent_turns = self._repository.list_recent_turns(session_id=session_id, limit=6)
        short_memory = build_short_term_context(recent_turns)
        long_term_candidates = self._long_term_memory.retrieve(session_id=session_id, query=user_text)
        compressed_long_memory = query_aware_compress(
            query=user_text,
            memory_texts=[item.text for item in long_term_candidates],
        )
        profile_summary = self._profile_extractor.build_summary(session_id=session_id)

        current_state = EmotionState.from_dict(self._repository.load_emotion_state(session_id=session_id))
        style_hint = current_state.style_hint()
        conversation_mode = self._conversation_mode_for(user_text)
        recall_decision = self._recall_service.build_hint(
            session_id=session_id,
            user_text=user_text,
            closeness=current_state.closeness,
        )

        messages = self._render_messages(
            user_input=user_text,
            short_memory=short_memory if short_memory else "（无）",
            long_memory=compressed_long_memory if compressed_long_memory else "（无）",
            profile_summary=profile_summary,
            style_hint=style_hint,
            relationship_stage=current_state.relationship_stage(),
            visible_mood=current_state.visible_mood(),
            recall_hint=recall_decision.hint if recall_decision is not None else "（无）",
            conversation_mode=conversation_mode,
        )
        assistant_text = self._provider.complete(messages, temperature=self._temperature).strip()
        if not assistant_text:
            assistant_text = "我在听。你可以再说一点，我会认真陪着你。"

        next_state = current_state.evolve(user_text=user_text, assistant_text=assistant_text)
        turn_id = self._repository.save_turn(
            session_id=session_id,
            user_message=user_text,
            assistant_message=assistant_text,
            memory_context=(
                f"[short]\n{short_memory}\n[long]\n{compressed_long_memory}\n[mode]\n{conversation_mode}\n[recall]\n"
                f"{recall_decision.hint if recall_decision is not None else ''}"
            ),
            emotion_snapshot=next_state.to_dict(),
            model_name=self._model_name,
            temperature=self._temperature,
        )
        self._repository.save_emotion_state(session_id=session_id, state=next_state.to_dict())
        self._long_term_memory.index_turn(
            session_id=session_id,
            user_text=user_text,
            assistant_text=assistant_text,
        )
        important_memory_ids = self._important_memory.extract_and_store(
            session_id=session_id,
            user_text=user_text,
            source_turn_id=turn_id,
        )
        self._profile_extractor.update_from_user_text(session_id=session_id, user_text=user_text)
        if recall_decision is not None:
            self._repository.mark_important_memory_recalled(recall_decision.memory_id)

        return OrchestratorOutput(
            assistant_text=assistant_text,
            emotion_state=next_state,
            recall_memory_id=recall_decision.memory_id if recall_decision is not None else None,
            important_memory_ids=tuple(important_memory_ids),
            conversation_mode=conversation_mode,
        )

    def _conversation_mode_for(self, user_text: str) -> str:
        normalized = user_text.strip().lower()
        if any(token in normalized for token in COMFORT_FIRST_TOKENS):
            return "comfort_first"
        if any(token in normalized for token in LOW_ENERGY_TOKENS):
            return "low_energy_short_reply"
        if any(token in normalized for token in CELEBRATE_TOKENS):
            return "celebrate_with_user"
        return "casual_chat"

    def _render_messages(
        self,
        user_input: str,
        short_memory: str,
        long_memory: str,
        profile_summary: str,
        style_hint: str,
        relationship_stage: str,
        visible_mood: str,
        recall_hint: str,
        conversation_mode: str,
    ) -> list[ChatMessage]:
        """Render prompt with LangChain templates."""
        try:
            from langchain_core.prompts import ChatPromptTemplate
        except ModuleNotFoundError:
            LOGGER.warning("langchain_core not installed, using direct string formatting fallback.")
            content = USER_PROMPT_TEMPLATE.format(
                user_input=user_input,
                short_memory=short_memory,
                long_memory=long_memory,
                profile_summary=profile_summary,
                style_hint=style_hint,
                relationship_stage=relationship_stage,
                visible_mood=visible_mood,
                recall_hint=recall_hint,
                conversation_mode=conversation_mode,
            )
            return [ChatMessage(role="system", content=SYSTEM_PROMPT), ChatMessage(role="user", content=content)]

        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", SYSTEM_PROMPT),
                ("human", USER_PROMPT_TEMPLATE),
            ]
        )
        rendered = prompt.format_messages(
            user_input=user_input,
            short_memory=short_memory,
            long_memory=long_memory,
            profile_summary=profile_summary,
            style_hint=style_hint,
            relationship_stage=relationship_stage,
            visible_mood=visible_mood,
            recall_hint=recall_hint,
            conversation_mode=conversation_mode,
        )
        messages: list[ChatMessage] = []
        for item in rendered:
            if item.type == "system":
                messages.append(ChatMessage(role="system", content=item.content))
            else:
                messages.append(ChatMessage(role="user", content=item.content))
        return messages
