
import os
from dotenv import load_dotenv

from azure.identity import InteractiveBrowserCredential
from azure.ai.projects import AIProjectClient

from azure.ai.projects.models import (
    AgentEndpointConfig,
    ProtocolConfiguration,
    ResponsesProtocolConfiguration,
    A2AProtocolConfiguration,
    AgentCard,
    AgentCardSkill,
)

load_dotenv()

PROJECT_ENDPOINT = os.getenv("PROJECT_ENDPOINT")

project_client = AIProjectClient(
    endpoint=PROJECT_ENDPOINT,
    credential=InteractiveBrowserCredential()
)

AGENTS = {
    "stock-fundamentals-assistant": {
        "description": "Specialist agent for company financial fundamentals.",
        "skill": {
            "id": "stock-fundamentals",
            "name": "Stock Fundamentals",
            "description": "Analyzes company financial statements, revenue, profitability, ratios and valuation."
        }
    },
    "stock-price-assistant": {
        "description": "Specialist agent for stock prices and market performance.",
        "skill": {
            "id": "stock-price",
            "name": "Stock Price",
            "description": "Retrieves and analyzes stock prices, historical movements and market performance."
        }
    },
    "stock-news-assistant": {
        "description": "Specialist agent for financial and stock market news.",
        "skill": {
            "id": "stock-news",
            "name": "Stock News",
            "description": "Retrieves and summarizes company news, financial news and market events."
        }
    }
}


def enable_incoming_a2a():

    for agent_name, config in AGENTS.items():

        print(f"\nEnabling incoming A2A: {agent_name}")

        try:

            updated_agent = project_client.agents.update_details(
                agent_name=agent_name,

                agent_endpoint=AgentEndpointConfig(
                    protocol_configuration=ProtocolConfiguration(
                        responses=ResponsesProtocolConfiguration(),
                        a2a=A2AProtocolConfiguration()
                    )
                ),

                agent_card=AgentCard(
                    version="1.0",
                    description=config["description"],
                    skills=[
                        AgentCardSkill(
                            id=config["skill"]["id"],
                            name=config["skill"]["name"],
                            description=config["skill"]["description"]
                        )
                    ]
                )
            )

            print("Successfully enabled incoming A2A")
            print("Agent:", updated_agent.name)

        except Exception as e:

            print("Failed:", agent_name)
            print(type(e).__name__, str(e))


if __name__ == "__main__":

    try:
        enable_incoming_a2a()

    finally:
        project_client.close()
