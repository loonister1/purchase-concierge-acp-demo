import asyncio
from types import SimpleNamespace

from acp_sdk.models import Message, MessagePart

from purchasing_concierge import remote_agent_connection as rac


def make_connection():
    return rac.RemoteAgentConnections(
        agent_name="burger_seller_agent",
        agent_description="Helps with creating burger orders",
        agent_url="http://localhost:10001",
    )


def send(connection, content="two cheeseburgers"):
    request = rac.ACPMessageRequest(
        message_id="message-1", content=content, context_id="session-1"
    )
    return asyncio.run(connection.send_message(request))


def fake_acp_client(monkeypatch, run_sync):
    """Replace the ACP client with a recorder delegating each run to run_sync."""
    calls = {}

    class FakeACPClient:
        def __init__(self, base_url):
            calls["base_url"] = base_url

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc_info):
            return False

        async def run_sync(self, agent, input):
            calls["agent"] = agent
            calls["input"] = input
            return run_sync()

    monkeypatch.setattr(rac, "ACPClient", FakeACPClient)
    return calls


def test_agent_info_reports_the_registered_identity():
    assert make_connection().get_agent_info() == {
        "name": "burger_seller_agent",
        "description": "Helps with creating burger orders",
        "url": "http://localhost:10001",
    }


def test_send_message_runs_the_named_agent_at_its_own_url(monkeypatch):
    output = [Message(parts=[MessagePart(content="order created")])]
    calls = fake_acp_client(monkeypatch, lambda: SimpleNamespace(output=output))

    response = send(make_connection())

    assert calls["base_url"] == "http://localhost:10001"
    assert calls["agent"] == "burger_seller_agent"
    assert [
        part.content for message in calls["input"] for part in message.parts
    ] == ["two cheeseburgers"]
    assert response.get_text_content() == "order created"


def test_send_message_returns_an_empty_response_when_the_remote_agent_fails(monkeypatch):
    def explode():
        raise ConnectionError("seller is down")

    fake_acp_client(monkeypatch, explode)

    response = send(make_connection())

    assert response.messages == []
    assert response.get_text_content() == ""
