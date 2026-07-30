import asyncio
from types import SimpleNamespace

from purchasing_concierge import purchasing_agent as pa


def discovering(monkeypatch, get_agents):
    class FakeACPClient:
        def __init__(self, base_url):
            self.base_url = base_url

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc_info):
            return False

        async def get_agents(self):
            return get_agents(self.base_url)

    monkeypatch.setattr(pa, "ACPClient", FakeACPClient)


def unreachable(base_url):
    raise ConnectionError("no ACP server at " + base_url)


def test_agents_advertised_by_the_acp_server_are_registered(monkeypatch):
    listing = {"name": "pizza_seller_agent", "description": "Sells pizza"}
    catalogue = SimpleNamespace(json=lambda: {"agents": [listing]})
    discovering(monkeypatch, lambda url: catalogue)
    agent = pa.PurchasingAgent(["http://localhost:10000"])

    asyncio.run(agent.before_agent_callback(callback_context=None))

    assert agent.list_remote_agents() == [listing]
    connection = agent.remote_agent_connections["pizza_seller_agent"]
    assert connection.agent_url == "http://localhost:10000"


def test_known_seller_ports_fall_back_to_their_default_identity(monkeypatch):
    discovering(monkeypatch, unreachable)
    agent = pa.PurchasingAgent(["http://localhost:10000", "http://localhost:10001"])

    asyncio.run(agent.before_agent_callback(callback_context=None))

    assert sorted(agent.remote_agent_connections) == [
        "burger_seller_agent",
        "pizza_seller_agent",
    ]


def test_an_unreachable_unknown_address_registers_nothing(monkeypatch):
    discovering(monkeypatch, unreachable)
    agent = pa.PurchasingAgent(["http://localhost:19999"])

    asyncio.run(agent.before_agent_callback(callback_context=None))

    assert agent.remote_agent_connections == {}
    assert agent.list_remote_agents() == []


def test_discovery_runs_only_once_per_agent(monkeypatch):
    attempts = []

    def record(base_url):
        attempts.append(base_url)
        raise ConnectionError("no ACP server")

    discovering(monkeypatch, record)
    agent = pa.PurchasingAgent(["http://localhost:10001"])

    asyncio.run(agent.before_agent_callback(callback_context=None))
    asyncio.run(agent.before_agent_callback(callback_context=None))

    assert attempts == ["http://localhost:10001"]
