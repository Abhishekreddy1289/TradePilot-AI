import os
import sys
from azure.identity import InteractiveBrowserCredential
from langchain_azure_ai.chat_models import AzureAIOpenAIApiChatModel
from langchain_core.tools import StructuredTool
from langchain_core.messages import AIMessage,ToolMessage,AIMessageChunk
from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver
from dotenv import load_dotenv

sys.path.append(
    os.path.dirname(os.path.dirname(os.path.abspath(__name__)))
)

from instructions import DeveloperInstructions
from market_fundamentals import FundamentalsAssistant
from market_news import NewsAssistant
from stock_price import StockPriceAssistant

class TradeAssistant:
    def __init__(self):
        self.project_endpoint = os.getenv("PROJECT_ENDPOINT")
        self.model_deployment_name= os.getenv("MODEL_DEPLOYMENT_NAME")
        self.finnhub_api = os.getenv("FINNHUB_API_KEY")
        if not self.project_endpoint or not self.model_deployment_name:
            raise ValueError("Missing Azure Project Endpoint and Model Deployment Name")
        self.llm = AzureAIOpenAIApiChatModel(
            endpoint=self.project_endpoint,
            model=self.model_deployment_name,
            credential=InteractiveBrowserCredential(),
            use_responses_api=False
        )
        self.trade_orchestration_agent = self.get_trade_orchestration_agent()

    def get_trade_orchestration_agent(self):
        try:
            print("Creating Trade Orchestration Agent....")
            tools =[
                StructuredTool.from_function(
                    func=FundamentalsAssistant().execute_fundamentals_agent
                )
            ]
        except Exception as e:
            print("Failed to create Orchestration Agent...")
            return {
                "Message": "Failed to create Orchestration Agent.",
                "Error":str(e)
            }
