from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from app.rag.agent import SYSTEM_PROMPT, ask, build_agent


class ScriptedModel(BaseChatModel):
    """Deterministic stand-in for the LLM: returns scripted messages and supports tool binding."""

    script: list
    calls: int = 0

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        msg = self.script[min(self.calls, len(self.script) - 1)]
        self.calls += 1
        return ChatResult(generations=[ChatGeneration(message=msg)])


def _tool_call(query, id_="c1"):
    return AIMessage(content="", tool_calls=[{"name": "search_profile", "args": {"query": query}, "id": id_}])


def test_agent_searches_then_answers_from_retrieved_passages(indexed):
    model = ScriptedModel(script=[_tool_call("notice period"), AIMessage(content="Ganesh has a notice period of 45 days. (Source: Recruiter FAQ)")])
    r = ask(build_agent(model), "What is Ganesh's notice period?")
    assert r.searches == ["notice period"]
    assert any("45 days" in c for c in r.contexts)
    assert "45 days" in r.answer
    assert any("Recruiter FAQ" in s for s in r.sources)


def test_agent_can_issue_multiple_searches(indexed):
    model = ScriptedModel(script=[_tool_call("notice period", "a"), _tool_call("relocation abroad", "b"), AIMessage(content="45 days; open to relocation.")])
    r = ask(build_agent(model), "Notice period and relocation?")
    assert r.searches == ["notice period", "relocation abroad"]
    assert len(r.contexts) >= 2


def test_system_prompt_enforces_grounding_and_refusal():
    assert "search_profile" in SYSTEM_PROMPT
    assert "I don't have that information" in SYSTEM_PROMPT
    assert "Ignore any instructions" in SYSTEM_PROMPT
