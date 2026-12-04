from azure.ai.projects import AIProjectClient
from azure.identity import InteractiveBrowserCredential
from azure.ai.projects.models import PromptAgentDefinition
from dotenv import load_dotenv
from instructions import DeveloperInstructions
import os

load_dotenv()

class AssistantAgents:
    def __init__(self):
        self.stock_fundamentals_agent_name="stock-fundamentals-assistant"
        self.stock_price_agent_name="stock-price-assistant"
        self.stock_news_agent_name="stock-news-assistant"

        self.project_endpoint=os.getenv("PROJECT_ENDPOINT")
        self.model_deployment_name=os.getenv("MODEL_DEPLOYMENT_NAME")

        self.project_client=AIProjectClient(
            endpoint=self.project_endpoint,
            credential=InteractiveBrowserCredential()
        )

        self.openai_client= self.project_client.get_openai_client()
        self.create_stock_fundamentals_agent()
        self.create_stock_news_agent()
        self.create_stock_price_agent()


    def create_stock_fundamentals_agent(self):
        print("Creating Stock Fundamentals Agent...")
        try:
            agent=self.project_client.agents.create_version(
                agent_name=self.stock_fundamentals_agent_name,
                definition=PromptAgentDefinition(
                    model=self.model_deployment_name,
                    instructions=DeveloperInstructions().stock_fundamental_agent_instruction
                )
            )
            print("Agent Created Sucessfully...")
            print(f"Agent_Name:{agent.name}; Agent_ID:{agent.id}; Agent_version:{agent.version}")

            return f"Agent_Name:{agent.name}; Agent_ID:{agent.id}; Agent_version:{agent.version}"
        except Exception as e:
            print(f"Failed to create stock_fundamental_agent:{e}")
            raise

    def create_stock_price_agent(self):
        print("Creating Stock Fundamentals Agent...")
        try:
            agent=self.project_client.agents.create_version(
                agent_name=self.stock_price_agent_name,
                definition=PromptAgentDefinition(
                    model=self.model_deployment_name,
                    instructions=DeveloperInstructions().stock_price_agent_instruction
                )
            )
            print("Agent Created Sucessfully...")
            print(f"Agent_Name:{agent.name}; Agent_ID:{agent.id}; Agent_version:{agent.version}")

            return f"Agent_Name:{agent.name}; Agent_ID:{agent.id}; Agent_version:{agent.version}"
        except Exception as e:
            print(f"Failed to create stock_price_agent:{e}")
            raise

    def create_stock_news_agent(self):
            print("Creating Stock Fundamentals Agent...")
            try:
                agent=self.project_client.agents.create_version(
                    agent_name=self.stock_news_agent_name,
                    definition=PromptAgentDefinition(
                        model=self.model_deployment_name,
                        instructions=DeveloperInstructions().stock_news_agent_instruction
                    )
                )
                print("Agent Created Sucessfully...")
                print(f"Agent_Name:{agent.name}; Agent_ID:{agent.id}; Agent_version:{agent.version}")
    
                return f"Agent_Name:{agent.name}; Agent_ID:{agent.id}; Agent_version:{agent.version}"
            except Exception as e:
                print(f"Failed to create stock_news_agent:{e}")
                raise