import asyncio
from types import SimpleNamespace

from purchasing_concierge.purchasing_agent import PurchasingAgent


def context(**state):
    return SimpleNamespace(state=state)


def test_no_active_agent_until_the_session_is_active():
    agent = PurchasingAgent([])

    assert agent.check_active_agent(context())["active_agent"] == "None"
    assert (
        agent.check_active_agent(
            context(session_id="s-1", session_active=False, active_agent="burger")
        )["active_agent"]
        == "None"
    )


def test_active_agent_is_reported_once_the_session_is_active():
    agent = PurchasingAgent([])

    active = agent.check_active_agent(
        context(session_id="s-1", session_active=True, active_agent="burger")
    )

    assert active == {"active_agent": "burger"}


def test_first_model_call_opens_a_session_with_a_generated_id():
    agent = PurchasingAgent([])
    callback_context = context()

    asyncio.run(agent.before_model_callback(callback_context, llm_request=None))

    assert callback_context.state["session_active"] is True
    assert callback_context.state["session_id"]


def test_reopening_a_session_keeps_the_existing_id():
    agent = PurchasingAgent([])
    callback_context = context(session_id="s-1", session_active=False)

    asyncio.run(agent.before_model_callback(callback_context, llm_request=None))

    assert callback_context.state["session_id"] == "s-1"
    assert callback_context.state["session_active"] is True


def test_root_instruction_lists_the_known_agents_and_the_active_one():
    agent = PurchasingAgent([])
    agent.agents = '{"name": "burger_seller_agent"}'

    instruction = agent.root_instruction(
        context(session_id="s-1", session_active=True, active_agent="burger_seller_agent")
    )

    assert '{"name": "burger_seller_agent"}' in instruction
    assert "Current active seller agent: burger_seller_agent" in instruction
