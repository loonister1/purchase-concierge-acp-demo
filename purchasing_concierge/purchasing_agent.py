"""
Copyright 2025 Google LLC

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    https://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
"""

import json
import uuid
from typing import List
import httpx
import asyncio

from google.adk import Agent
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.agents.callback_context import CallbackContext
from google.adk.tools.tool_context import ToolContext
from .remote_agent_connection import RemoteAgentConnections, ACPMessageRequest, ACPMessageResponse

from acp_sdk.client import Client as ACPClient


class PurchasingAgent:
    """The purchasing agent.

    This is the agent responsible for choosing which remote seller agents to send
    tasks to and coordinate their work.
    """

    def __init__(
        self,
        remote_agent_addresses: List[str],
    ):
        self.remote_agent_connections: dict[str, RemoteAgentConnections] = {}
        self.remote_agent_addresses = remote_agent_addresses
        self.agent_info: dict[str, dict] = {}
        self.agents = ""
        self.acp_client_init_status = False

    def create_agent(self) -> Agent:
        return Agent(
            model="gemini-2.5-flash-lite",
            name="purchasing_agent",
            instruction=self.root_instruction,
            before_model_callback=self.before_model_callback,
            before_agent_callback=self.before_agent_callback,
            description=(
                "This purchasing agent orchestrates the decomposition of the user purchase request into"
                " tasks that can be performed by the seller agents."
            ),
            tools=[
                self.send_task,
            ],
        )

    def root_instruction(self, context: ReadonlyContext) -> str:
        current_agent = self.check_active_agent(context)
        return f"""You are an expert purchasing delegator that can delegate the user product inquiry and purchase request to the
appropriate seller remote agents.

Execution:
- For actionable tasks, you can use `send_task` to assign tasks to remote agents to perform.
- When the remote agent is repeatedly asking for user confirmation, assume that the remote agent doesn't have access to user's conversation context. 
    So improve the task description to include all the necessary information related to that agent
- Never ask user permission when you want to connect with remote agents. If you need to make connection with multiple remote agents, directly
    connect with them without asking user permission or asking user preference
- Always show the detailed response information from the seller agent and propagate it properly to the user. 
- If the remote seller is asking for confirmation, rely the confirmation question with proper and necessary information to the user if the user haven't do so. 
- If the user already confirmed the related order in the past conversation history, you can confirm on behalf of the user
- Do not give irrelevant context to remote seller agent. For example, ordered pizza item is not relevant for the burger seller agent
- Never ask order confirmation to the remote seller agent 

Please rely on tools to address the request, and don't make up the response. If you are not sure, please ask the user for more details.
Focus on the most recent parts of the conversation primarily.

If there is an active agent, send the request to that agent with the update task tool.

Agents:
{self.agents}

Current active seller agent: {current_agent["active_agent"]}
"""

    def check_active_agent(self, context: ReadonlyContext):
        state = context.state
        if (
            "session_id" in state
            and "session_active" in state
            and state["session_active"]
            and "active_agent" in state
        ):
            return {"active_agent": f"{state['active_agent']}"}
        return {"active_agent": "None"}

    async def before_agent_callback(self, callback_context: CallbackContext):
        if not self.acp_client_init_status:
            for address in self.remote_agent_addresses:
                try:
                    # Discover ACP agents at the address
                    async with ACPClient(base_url=address) as client:
                        # Get available agents from ACP server
                        agents_response = await client.get_agents()
                        
                        # Parse agent information from discovery
                        if hasattr(agents_response, 'json'):
                            agents_data = agents_response.json()
                        else:
                            # Fallback for different response formats
                            agents_data = {"agents": []}
                            
                        for agent_data in agents_data.get("agents", []):
                            agent_name = agent_data.get("name", "unknown_agent")
                            agent_description = agent_data.get("description", "No description available")
                            
                            remote_connection = RemoteAgentConnections(
                                agent_name=agent_name,
                                agent_description=agent_description,
                                agent_url=address
                            )
                            self.remote_agent_connections[agent_name] = remote_connection
                            self.agent_info[agent_name] = {
                                "name": agent_name,
                                "description": agent_description,
                                "url": address
                            }
                except Exception as e:
                    print(f"ERROR: Failed to discover ACP agents from: {address}, error: {e}")
                    # Create default agent connections for known seller agents
                    if "burger" in address.lower() or ":10001" in address:
                        agent_name = "burger_seller_agent"
                        agent_description = "Helps with creating burger orders"
                    elif "pizza" in address.lower() or ":10000" in address:
                        agent_name = "pizza_seller_agent"
                        agent_description = "Helps with creating pizza orders"
                    else:
                        continue
                    
                    remote_connection = RemoteAgentConnections(
                        agent_name=agent_name,
                        agent_description=agent_description,
                        agent_url=address
                    )
                    self.remote_agent_connections[agent_name] = remote_connection
                    self.agent_info[agent_name] = {
                        "name": agent_name,
                        "description": agent_description,
                        "url": address
                    }
                    
            agent_info = []
            for ra in self.list_remote_agents():
                agent_info.append(json.dumps(ra))
            self.agents = "\n".join(agent_info)
            self.acp_client_init_status = True

    async def before_model_callback(
        self, callback_context: CallbackContext, llm_request
    ):
        state = callback_context.state
        if "session_active" not in state or not state["session_active"]:
            if "session_id" not in state:
                state["session_id"] = str(uuid.uuid4())
            state["session_active"] = True

    def list_remote_agents(self):
        """List the available remote agents you can use to delegate the task."""
        if not self.remote_agent_connections:
            return []

        remote_agent_info = []
        for agent_info in self.agent_info.values():
            print(f"Found agent info: {agent_info}")
            print("=" * 100)
            remote_agent_info.append(
                {"name": agent_info["name"], "description": agent_info["description"]}
            )
        return remote_agent_info

    def send_task(self, agent_name: str, task: str, tool_context: ToolContext):
        """Sends a task to remote seller agent using ACP protocol

        This will send a message to the remote agent named agent_name.

        Args:
            agent_name: The name of the agent to send the task to.
            task: The comprehensive conversation context summary
                and goal to be achieved regarding user inquiry and purchase request.
            tool_context: The tool context this method runs in.

        Returns:
            A string response from the agent.
        """
        if agent_name not in self.remote_agent_connections:
            raise ValueError(f"Agent {agent_name} not found")
        state = tool_context.state
        state["active_agent"] = agent_name
        client = self.remote_agent_connections[agent_name]
        if not client:
            raise ValueError(f"Client not available for {agent_name}")
        session_id = state["session_id"]
        
        message_id = ""
        if "input_message_metadata" in state:
            if "message_id" in state["input_message_metadata"]:
                message_id = state["input_message_metadata"]["message_id"]
        if not message_id:
            message_id = str(uuid.uuid4())

        # Create ACP message request
        message_request = ACPMessageRequest(
            message_id=message_id,
            content=task,
            context_id=session_id
        )
        
        # Send message using ACP
        try:
            # Run the async method in the current event loop
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # Create a task and wait for it
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    future = executor.submit(asyncio.run, client.send_message(message_request))
                    send_response = future.result(timeout=30)
            else:
                send_response = asyncio.run(client.send_message(message_request))
                
            print(f"ACP send_response success: {send_response.success}")
            
            if not send_response.success:
                print("received non-success response. Aborting get task")
                return None

            # Extract text content from ACP response
            response_text = send_response.get_text_content()
            print(f"ACP response content: {response_text}")
            
            return response_text

        except Exception as e:
            print(f"Error sending task via ACP: {e}")
            return f"Error communicating with {agent_name}: {str(e)}"
