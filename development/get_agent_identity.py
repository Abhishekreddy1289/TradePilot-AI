
import os
from dotenv import load_dotenv

from azure.identity import InteractiveBrowserCredential
from azure.ai.projects import AIProjectClient

load_dotenv()

project_client = AIProjectClient(
    endpoint=os.getenv("PROJECT_ENDPOINT"),
    credential=InteractiveBrowserCredential(),
    allow_preview=True
)

AGENTS = [
    "trading-assistant",
    "test-stock-price-supervisor"
]

try:

    for agent_name in AGENTS:

        print(f"\nChecking agent: {agent_name}")

        agent = project_client.agents.get(
            agent_name=agent_name
        )

        identity = agent.instance_identity

        if identity:

            if isinstance(identity, dict):
                principal_id = identity.get("principal_id")
            else:
                principal_id = identity.principal_id

            print("Agent:", agent.name)
            print("Instance Identity:", principal_id)

        else:

            print("Instance Identity is NULL")
            print("Inspecting agent details:")

            if hasattr(agent, "as_dict"):
                print(agent.as_dict())
            elif hasattr(agent, "model_dump"):
                print(agent.model_dump())
            else:
                print(agent)

finally:
    project_client.close()
