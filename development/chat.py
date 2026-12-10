
import os
import json
from dotenv import load_dotenv

from azure.identity import InteractiveBrowserCredential
from azure.ai.projects import AIProjectClient

load_dotenv()

# --------------------------------------------------
# Configuration
# --------------------------------------------------

PROJECT_ENDPOINT = os.getenv("PROJECT_ENDPOINT")
AGENT_NAME = "trading-assistant"


# --------------------------------------------------
# Utility: Convert SDK objects to dictionaries
# --------------------------------------------------

def to_dict(obj):
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json", exclude_none=True)

    if hasattr(obj, "as_dict"):
        return obj.as_dict()

    if isinstance(obj, dict):
        return obj

    return str(obj)


def print_json(data):
    print(json.dumps(data, indent=4, default=str))


# --------------------------------------------------
# Initialize Foundry Client
# --------------------------------------------------

credential = InteractiveBrowserCredential()

project_client = AIProjectClient(
    endpoint=PROJECT_ENDPOINT,
    credential=credential
)

openai_client = project_client.get_openai_client()


# --------------------------------------------------
# Get Agent Information
# --------------------------------------------------

def show_agent_information():

    print("\n" + "=" * 70)
    print("AGENT CONFIGURATION")
    print("=" * 70)

    try:
        agent = project_client.agents.get(
            agent_name=AGENT_NAME
        )

        agent_data = to_dict(agent)

        print("\nAgent Details:")
        print_json(agent_data)

        # Find tool definitions in the returned agent object
        definition = agent_data.get("definition", {})
        tools = definition.get("tools", [])

        print("\n" + "-" * 70)
        print(f"CONFIGURED TOOLS: {len(tools)}")
        print("-" * 70)

        for index, tool in enumerate(tools, start=1):

            print(f"\nTool #{index}")
            print_json(tool)

            tool_type = (
                tool.get("type")
                or tool.get("kind")
                or "Unknown"
            )

            print("Tool Type:", tool_type)

            if tool_type == "function":
                print("Function Name:", tool.get("name"))
                print("Description:", tool.get("description"))
                print("Parameters:")
                print_json(tool.get("parameters", {}))

            elif tool_type in ["a2a", "agent_reference"]:
                print("A2A Tool Configuration:")
                print_json(tool)

    except Exception as e:
        print("Unable to retrieve agent configuration:", e)


# --------------------------------------------------
# Display Runtime Tool Information
# --------------------------------------------------

def inspect_response(response):

    print("\n" + "=" * 70)
    print("RESPONSE EXECUTION DETAILS")
    print("=" * 70)

    for index, item in enumerate(response.output, start=1):

        item_data = to_dict(item)
        item_type = getattr(item, "type", "unknown")

        print(f"\nOUTPUT ITEM #{index}")
        print("Item Type:", item_type)

        # Print complete output item
        print_json(item_data)

        # Function tool call
        if item_type == "function_call":

            print("\n[FUNCTION TOOL CALL]")
            print("Function Name:", getattr(item, "name", None))
            print("Call ID:", getattr(item, "call_id", None))
            print("Arguments:", getattr(item, "arguments", None))

        # MCP tool call
        elif item_type == "mcp_call":

            print("\n[MCP TOOL CALL]")
            print("Tool Name:", getattr(item, "name", None))
            print("Arguments:", getattr(item, "arguments", None))
            print("Output:", getattr(item, "output", None))

        # A2A or connected agent output
        elif "a2a" in str(item_type).lower():

            print("\n[A2A EXECUTION]")
            print_json(item_data)

        # Final assistant message
        elif item_type == "message":

            print("\n[ASSISTANT MESSAGE]")

            for content in getattr(item, "content", []):

                content_type = getattr(content, "type", None)

                print("Content Type:", content_type)

                if hasattr(content, "text"):
                    print("Message:", content.text)


# --------------------------------------------------
# Create Conversation
# --------------------------------------------------

conversation = openai_client.conversations.create()

conversation_id = conversation.id


# --------------------------------------------------
# Chat Function
# --------------------------------------------------

def chat_with_trading_assistant(user_query: str):

    try:

        print("\n" + "=" * 70)
        print("USER QUERY:", user_query)
        print("=" * 70)

        response = openai_client.responses.create(
            conversation=conversation_id,
            input=user_query,
            extra_body={
                "agent_reference": {
                    "name": AGENT_NAME,
                    "type": "agent_reference"
                }
            }
        )

        # Inspect all returned output items
        inspect_response(response)

        print("\n" + "=" * 70)
        print("FINAL RESPONSE")
        print("=" * 70)

        print(response.output_text)

        return response.output_text

    except Exception as e:

        print("\n========== API ERROR ==========")
        print("Error Type:", type(e).__name__)
        print("Error:", e)

        if hasattr(e, "response"):
            print("HTTP Response:", e.response)

        print("================================")

        return None


# --------------------------------------------------
# Main
# --------------------------------------------------

if __name__ == "__main__":

    show_agent_information()

    print("\n========================================")
    print("       TradeAI Assistant Chatbot")
    print("========================================")
    print("Agent:", AGENT_NAME)
    print("Conversation:", conversation_id)
    print("Type 'exit' to quit.")
    print("========================================\n")

    while True:

        user_query = input("\nYou: ").strip()

        if user_query.lower() in ["exit", "quit", "bye"]:
            print("\nTradeAI Assistant: Goodbye!")
            break

        if not user_query:
            continue

        chat_with_trading_assistant(user_query)
