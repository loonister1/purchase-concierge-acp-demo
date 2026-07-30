from types import SimpleNamespace

from acp_sdk.models import Message, MessagePart

from purchasing_concierge.remote_agent_connection import (
    ACPMessageRequest,
    ACPMessageResponse,
)


def test_message_request_exposes_the_id_under_the_acp_field_name():
    request = ACPMessageRequest(
        message_id="message-1", content="two cheeseburgers", context_id="session-1"
    )

    assert request.id == "message-1"
    assert request.content == "two cheeseburgers"
    assert request.context_id == "session-1"


def test_text_content_joins_every_part_of_every_message():
    response = ACPMessageResponse(
        [
            Message(parts=[MessagePart(content="one"), MessagePart(content="two")]),
            Message(parts=[MessagePart(content="three")]),
        ]
    )

    assert response.get_text_content() == "one\ntwo\nthree"


def test_text_content_of_an_empty_response_is_blank():
    assert ACPMessageResponse([]).get_text_content() == ""


def test_text_content_skips_parts_that_carry_no_content():
    message = SimpleNamespace(parts=[SimpleNamespace(), MessagePart(content="kept")])

    assert ACPMessageResponse([message]).get_text_content() == "kept"
