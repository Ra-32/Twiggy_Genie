import asyncio
import json
from types import SimpleNamespace

from google.genai import errors as genai_errors
from google.genai import types as genai_types

from app import agent


def test_gemini_function_call_and_response_round_trip():
    messages = [
        {"role": "system", "content": "Use the menu tools."},
        {"role": "user", "content": "Find dosa"},
        {"role": "assistant", "content": None, "tool_calls": [{
            "id": "call-1",
            "function": {"name": "get_menu", "arguments": "{\"restaurant_id\":\"R001\"}"},
        }]},
        {"role": "tool", "tool_call_id": "call-1", "content": "{\"dishes\":[]}"},
    ]

    contents = agent.gemini_contents(messages)

    assert [item.role for item in contents] == ["user", "model", "user"]
    assert contents[1].parts[0].function_call.id == "call-1"
    assert contents[1].parts[0].function_call.name == "get_menu"
    assert contents[2].parts[0].function_response.id == "call-1"
    assert contents[2].parts[0].function_response.name == "get_menu"
    assert contents[2].parts[0].function_response.response == {"dishes": []}


def test_gemini_completion_maps_mcp_tools_and_usage():
    class FakeModels:
        async def generate_content(self, **kwargs):
            self.kwargs = kwargs
            return SimpleNamespace(
                candidates=[SimpleNamespace(content=SimpleNamespace(parts=[
                    genai_types.Part(text="Checking the menu."),
                    genai_types.Part(function_call=genai_types.FunctionCall(
                        id="call-2", name="get_menu", args={"restaurant_id": "R001"},
                    )),
                ]))],
                usage_metadata=SimpleNamespace(prompt_token_count=12, candidates_token_count=4),
            )

    models = FakeModels()
    client = SimpleNamespace(aio=SimpleNamespace(models=models))
    messages = [
        {"role": "system", "content": "Follow safety rules."},
        {"role": "user", "content": "Show the menu"},
    ]
    definitions = [{
        "type": "function",
        "function": {
            "name": "get_menu",
            "description": "Read a restaurant menu",
            "parameters": {"type": "object", "properties": {"restaurant_id": {"type": "string"}}},
        },
    }]

    response = asyncio.run(agent.gemini_completion(client, messages, definitions))

    assert models.kwargs["model"] == agent.GEMINI_MODEL
    assert models.kwargs["config"].system_instruction == "Follow safety rules."
    assert models.kwargs["config"].tools[0].function_declarations[0].name == "get_menu"
    assert response.choices[0].message.content == "Checking the menu."
    call = response.choices[0].message.tool_calls[0]
    assert call.id == "call-2"
    assert call.function.name == "get_menu"
    assert json.loads(call.function.arguments) == {"restaurant_id": "R001"}
    assert response.usage.prompt_tokens == 12
    assert response.usage.completion_tokens == 4


def test_gemini_is_primary_when_selected(monkeypatch):
    monkeypatch.setattr(agent, "AI_PROVIDER", "gemini")
    monkeypatch.setattr(agent, "_blocked_providers", {})
    expected = SimpleNamespace(choices=[], usage=None)

    async def gemini(*args):
        return expected

    async def groq(*args):
        raise AssertionError("Groq should not run when Gemini succeeds")

    monkeypatch.setattr(agent, "gemini_completion", gemini)
    monkeypatch.setattr(agent, "completion_with_fallback", groq)
    response, selected = asyncio.run(agent.completion_with_provider(object(), object(), [], []))

    assert response is expected
    assert selected == "gemini"


def test_gemini_failure_falls_back_to_groq_without_logging_provider_body(monkeypatch, caplog):
    monkeypatch.setattr(agent, "_blocked_providers", {})
    expected = SimpleNamespace(choices=[], usage=None)

    async def gemini(*args):
        raise genai_errors.APIError(503, {"message": "private provider detail"})

    async def groq(*args):
        return expected

    monkeypatch.setattr(agent, "gemini_completion", gemini)
    monkeypatch.setattr(agent, "completion_with_fallback", groq)
    with caplog.at_level("WARNING"):
        response, selected = asyncio.run(
            agent.completion_with_provider(object(), object(), [], [], preferred="gemini")
        )

    assert response is expected
    assert selected == "groq"
    assert "private provider detail" not in caplog.text


def test_groq_rate_limit_switches_to_gemini(monkeypatch):
    monkeypatch.setattr(agent, "AI_PROVIDER", "groq")
    monkeypatch.setattr(agent, "_blocked_providers", {})
    expected = SimpleNamespace(choices=[], usage=None)

    async def groq(*args):
        return None

    async def gemini(*args):
        return expected

    monkeypatch.setattr(agent, "completion_with_fallback", groq)
    monkeypatch.setattr(agent, "gemini_completion", gemini)
    response, selected = asyncio.run(agent.completion_with_provider(object(), object(), [], []))

    assert response is expected
    assert selected == "gemini"


def test_both_provider_failures_return_no_completion_and_cool_down_gemini(monkeypatch, caplog):
    monkeypatch.setattr(agent, "AI_PROVIDER", "gemini")
    monkeypatch.setattr(agent, "_blocked_providers", {})

    async def gemini(*args):
        raise genai_errors.APIError(429, {"message": "secret response body"})

    async def groq(*args):
        return None

    monkeypatch.setattr(agent, "gemini_completion", gemini)
    monkeypatch.setattr(agent, "completion_with_fallback", groq)
    with caplog.at_level("WARNING"):
        response, selected = asyncio.run(agent.completion_with_provider(object(), object(), [], []))

    assert response is None
    assert selected is None
    assert "secret response body" not in caplog.text
    assert "gemini" in agent._blocked_providers


def test_chat_stream_does_not_return_provider_exception_text(monkeypatch):
    from app import main

    async def broken_provider(*args):
        if False:
            yield None
        raise RuntimeError("private provider response")

    monkeypatch.setattr(main, "respond", broken_provider)
    response = asyncio.run(main.chat(
        main.ChatInput(message="Hello"),
        SimpleNamespace(id="test-user"),
        "Bearer test-token",
    ))

    async def collect():
        return "".join([chunk async for chunk in response.body_iterator])

    stream = asyncio.run(collect())
    assert "temporarily unavailable" in stream
    assert "private provider response" not in stream
