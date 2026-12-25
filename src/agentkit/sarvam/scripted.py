"""A router and a model that follow rules given by a test. They need no key and no network."""
import re
from typing import Any
from uuid import uuid4

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.utils.function_calling import convert_to_openai_tool


class ScriptedRouter:
    """The first rule that matches gives the label, always with the score 0.9."""

    def __init__(self, rules: list[tuple[str, str]]):
        self.rules = rules

    async def decide(self, text: str, questions: dict[str, dict[str, str]]) -> dict[str, dict[str, float]]:
        hits = [label for pattern, label in self.rules if re.search(pattern, text, re.IGNORECASE)]
        return {name: {label: 0.9 for label in [h for h in hits if h in labels][:1]} for name, labels in questions.items()}


class ScriptedChat(BaseChatModel):
    """Each rule is (regex, (tool, inputs)), (regex, [several of them]) or (regex, "words"), tried on the last thing the person wrote."""

    rules: list[tuple[str, Any]]
    bound: frozenset[str] = frozenset()      # a tool that was not given to the model cannot be called

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        names = frozenset(convert_to_openai_tool(t)["function"]["name"] for t in tools)
        return self.model_copy(update={"bound": names})

    def _generate(self, messages: list[BaseMessage], stop=None, run_manager=None, **kwargs) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=self._reply(messages))])

    def _reply(self, messages: list[BaseMessage]) -> AIMessage:
        if isinstance(messages[-1], ToolMessage):            # it repeats what the first tool of this step said
            first = next((i for i in range(len(messages) - 1, -1, -1) if not isinstance(messages[i], ToolMessage)), -1) + 1
            return AIMessage(messages[first].text)
        said = next((m.text for m in reversed(messages) if isinstance(m, HumanMessage)), "")
        for pattern, does in self.rules:
            if not re.search(pattern, said, re.IGNORECASE):
                continue
            if isinstance(does, str):
                return AIMessage(does)
            calls = [{"name": t, "args": a, "id": uuid4().hex} for t, a in (does if isinstance(does, list) else [does]) if t in self.bound]
            if calls:
                return AIMessage("", tool_calls=calls)
        return AIMessage("I am not sure.")
