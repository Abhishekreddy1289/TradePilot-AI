
import os
from dotenv import load_dotenv

from azure.identity import InteractiveBrowserCredential
from azure.ai.projects import AIProjectClient

from azure.ai.projects.models import (
    A2ATool,
    A2AProtocolVersion,
    PromptAgentDefinition,
)

load_dotenv()

# --------------------------------------------------
# Configuration
# --------------------------------------------------

PROJECT_ENDPOINT = os.getenv("PROJECT_ENDPOINT")
MODEL_DEPLOYMENT_NAME = os.getenv("MODEL_DEPLOYMENT_NAME")

CONNECTION_NAME = "stock-price-connection"
TEST_AGENT_NAME = "test-stock-price-supervisor"


# --------------------------------------------------
# Initialize Foundry
# --------------------------------------------------

project_client = AIProjectClient(
    endpoint=PROJECT_ENDPOINT,
    credential=InteractiveBrowserCredential(),
    allow_preview=True
)


def test_a2a_connection():

    openai_client = None

    try:

        # 1. Retrieve stock price connection
        connection = project_client.connections.get(
            CONNECTION_NAME
        )

        print("Connection retrieved successfully")
        print("Connection ID:", connection.id)

        # 2. Create A2A tool
        a2a_tool = A2ATool(
            a2a_version=A2AProtocolVersion.V1_0,
            project_connection_id=connection.id
        )

        # 3. Create temporary supervisor with ONE A2A tool
        agent = project_client.agents.create_version(
            agent_name=TEST_AGENT_NAME,
            definition=PromptAgentDefinition(
                model=MODEL_DEPLOYMENT_NAME,
                instructions="""
                You are a supervisor agent.

                You have exactly one remote specialist agent:
                Stock Price Assistant.

                You MUST invoke the remote agent for every request.
                Do not answer from your own knowledge.

                Return the specialist agent's response.
                """,
                tools=[a2a_tool]
            )
        )

        print("\nTemporary agent created")
        print("Agent:", agent.name)
        print("Version:", agent.version)

        # 4. Get OpenAI client
        openai_client = project_client.get_openai_client()

        # 5. Force A2A tool invocation
        print("\nInvoking Stock Price Assistant...")

        response = openai_client.responses.create(
            tool_choice="required",
            input=(
                "Describe your capabilities and explain "
                "what stock price information you can provide."
            ),
            extra_body={
                "agent_reference": {
                    "name": agent.name,
                    "type": "agent_reference"
                }
            }
        )

        # 6. Inspect response
        print("\n========== RESPONSE OUTPUT ==========")

        for item in response.output:

            print("\nOutput Type:", item.type)

            if hasattr(item, "model_dump"):
                print(item.model_dump())
            else:
                print(item)

        print("\n========== FINAL RESPONSE ==========")
        print(response.output_text)

        print("\nA2A test completed successfully!")

    except Exception as e:

        print("\n========== A2A TEST FAILED ==========")
        print("Error Type:", type(e).__name__)
        print("Error:", str(e))

        if hasattr(e, "body"):
            print("Error Body:", e.body)

        if hasattr(e, "response") and e.response:
            print("Headers:", dict(e.response.headers))

        print("====================================")

    finally:

        if openai_client:
            openai_client.close()

        project_client.close()


if __name__ == "__main__":
    test_a2a_connection()
