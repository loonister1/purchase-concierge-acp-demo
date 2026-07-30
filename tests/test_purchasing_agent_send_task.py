import asyncio
from types import SimpleNamespace

import pytest

from purchasing_concierge.purchasing_agent import PurchasingAgent


class FakeSeller:
    def __init__(self, success=True, text="order created", error=None):
        self.response = SimpleNamespace(success=success, get_text_content=lambda: text)
        self.error = error
        self.requests = []

    async def send_message(self, message_request):
        self.requests.append(message_request)
        if self.error:
            raise self.error
        return self.response


def agent_with(seller, **state):
    agent = PurchasingAgent([])
    agent.remote_agent_connections["burger_seller_agent"] = seller
    state.setdefault("session_id", "session-1")
    return agent, SimpleNamespace(state=state)


def send_task(agent, agent_name, task, tool_context):
    """Call the tool the way ADK does: synchronously from a running event loop."""
    async def call():
        return agent.send_task(agent_name, task, tool_context)
    return asyncio.run(call())


def test_sending_to_an_unregistered_agent_is_rejected():
    agent, tool_context = agent_with(FakeSeller())

    with pytest.raises(ValueError, match="pizza_seller_agent"):
        send_task(agent, "pizza_seller_agent", "one margherita", tool_context)


def test_task_is_forwarded_and_the_seller_becomes_the_active_agent():
    seller = FakeSeller(text="order created")
    agent, tool_context = agent_with(seller)

    result = send_task(agent, "burger_seller_agent", "two cheeseburgers", tool_context)

    assert result == "order created"
    assert tool_context.state["active_agent"] == "burger_seller_agent"
    request = seller.requests[0]
    assert request.content == "two cheeseburgers"
    assert request.context_id == "session-1"
    assert request.id


def test_incoming_message_id_is_reused_for_the_outgoing_request():
    seller = FakeSeller()
    agent, tool_context = agent_with(
        seller, input_message_metadata={"message_id": "message-7"}
    )

    send_task(agent, "burger_seller_agent", "two cheeseburgers", tool_context)

    assert seller.requests[0].id == "message-7"


def test_an_unsuccessful_send_yields_no_response():
    agent, tool_context = agent_with(FakeSeller(success=False))

    assert send_task(agent, "burger_seller_agent", "two burgers", tool_context) is None


def test_a_transport_failure_is_reported_against_the_named_agent():
    agent, tool_context = agent_with(FakeSeller(error=ConnectionError("seller down")))

    result = send_task(agent, "burger_seller_agent", "two burgers", tool_context)

    assert "burger_seller_agent" in result
    assert "seller down" in result
