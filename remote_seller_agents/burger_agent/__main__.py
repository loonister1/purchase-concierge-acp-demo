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

from acp_sdk.server import Server
from collections.abc import AsyncGenerator
from acp_sdk.models import Message
from agent import BurgerSellerAgent
import uvicorn
from dotenv import load_dotenv
import logging
import os
import click

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize the ACP Server
server = Server()

@server.agent()
async def burger_seller_agent(
    input: list[Message], context
) -> AsyncGenerator:
    """
    A burger seller agent that helps with creating burger orders.
    This agent specializes in handling burger menu inquiries and order creation.
    """
    print(f"ACP Burger Agent received a request with {len(input)} message(s).")
    
    # Extract the input text from the messages
    input_text = ""
    for message in input:
        for part in message.parts:
            if hasattr(part, 'content'):
                input_text += str(part.content) + " "
    
    input_text = input_text.strip()
    
    # Yield a "thought" process step, visible to the client
    yield {"thought": "Processing burger order request..."}
    
    # Get the session ID from context if available
    session_id = getattr(context, 'session_id', 'default_session')
    
    # Create the burger agent and invoke it
    burger_agent = BurgerSellerAgent()
    try:
        result = burger_agent.invoke(input_text, session_id)
        print(f"Burger Agent Result: {result}")
        
        # Return the result as a message
        from acp_sdk.models import MessagePart
        yield Message(parts=[MessagePart(content=str(result))])
        
    except Exception as e:
        error_msg = f"Error processing burger order: {str(e)}"
        print(error_msg)
        yield Message(parts=[MessagePart(content=error_msg)])


@click.command()
@click.option("--host", "host", default="0.0.0.0")
@click.option("--port", "port", default=None)
def main(host, port):
    """Entry point for the ACP + CrewAI Burger Seller Agent."""
    try:
        # Use PORT environment variable if set (for Cloud Run), otherwise use provided port or default
        if port is None:
            port = int(os.environ.get("PORT", 10001))
        
        print(f"Starting ACP Burger Agent Server at http://{host}:{port}")
        print(f"You can discover agents at http://{host}:{port}/agents")
        
        # Run the ACP server
        server.run(host=host, port=port)
        
        logger.info(f"Started server on {host}:{port}")
    except Exception as e:
        logger.error(f"An error occurred during server startup: {e}")
        exit(1)


if __name__ == "__main__":
    main()
