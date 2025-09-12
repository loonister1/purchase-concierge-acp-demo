from typing import Callable, Any
import asyncio
import httpx
from acp_sdk.client import Client as ACPClient
from acp_sdk.models import Message, MessagePart
from uuid import uuid4
from dotenv import load_dotenv
import json
import requests

load_dotenv()


class ACPMessageRequest:
    """ACP Message Request equivalent to A2A SendMessageRequest"""
    def __init__(self, message_id: str, content: str, context_id: str):
        self.id = message_id
        self.content = content
        self.context_id = context_id


class ACPMessageResponse:
    """ACP Message Response equivalent to A2A SendMessageResponse"""
    def __init__(self, messages: list[Message]):
        self.messages = messages
        self.success = True
        
    def get_text_content(self) -> str:
        """Extract text content from ACP response"""
        content_parts = []
        for message in self.messages:
            for part in message.parts:
                if hasattr(part, 'content'):
                    content_parts.append(str(part.content))
        return "\n".join(content_parts)


class RemoteAgentConnections:
    """A class to hold the connections to the remote agents using ACP."""

    def __init__(self, agent_name: str, agent_description: str, agent_url: str):
        print(f"agent_name: {agent_name}")
        print(f"agent_description: {agent_description}")
        print(f"agent_url: {agent_url}")
        self.agent_name = agent_name
        self.agent_description = agent_description
        self.agent_url = agent_url
        self._httpx_client = httpx.AsyncClient(timeout=30)

    def get_agent_info(self) -> dict:
        """Get agent information equivalent to AgentCard"""
        return {
            "name": self.agent_name,
            "description": self.agent_description,
            "url": self.agent_url
        }

    async def send_message(self, message_request: ACPMessageRequest) -> ACPMessageResponse:
        """Send message using ACP protocol"""
        try:
            async with ACPClient(base_url=self.agent_url) as client:
                # Create ACP message
                input_message = Message(
                    parts=[MessagePart(content=message_request.content)]
                )
                
                # Execute the agent run and wait for the complete response
                run_response = await client.run_sync(
                    agent=self.agent_name,
                    input=[input_message],
                )
                
                return ACPMessageResponse(run_response.output)
                
        except Exception as e:
            print(f"Error sending message via ACP: {e}")
            # Return empty response on error
            return ACPMessageResponse([])
