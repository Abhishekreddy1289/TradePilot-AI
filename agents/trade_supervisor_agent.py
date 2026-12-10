import os
from typing import Dict
import sys
from dotenv import load_dotenv
from azure.identity import InteractiveBrowserCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import (
    A2AProtocolVersion,
    A2ATool,
    PromptAgentDefinition,
)
from openai import BadRequestError
sys.path.append(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

from instructions import DeveloperInstructions

#Configuration
load_dotenv()


#Trading Assistant
class TradingAssistant:

    def __init__(self):
        '''Initialize all variables'''
        self.project_endpoint=os.getenv("PROJECT_ENDPOINT")
        self.model_deployment_name=os.getenv("MODEL_DEPLOYMENT_NAME")
        if not self.project_endpoint or not self.model_deployment_name:
            raise ValueError("PROJECT_ENDPOINT or MODEL_DEPLOYMENT_NAME is missing")

        self.project_client=AIProjectClient(
            credential=InteractiveBrowserCredential(),
            endpoint=self.project_endpoint
        )
        self.agent_name="trading-assistant"
        self.a2a_connections:Dict[str,str] = {
            "stock_fundamentals":"stock-fundamentals-connection",
            "stock_price":"stock-price-connection",
            "stock_news":"stock-news-connection"
        }
        self.agent=None
        self.a2a_tools=[]
        self.developer_instructions=DeveloperInstructions()

    #Create A2A tools for multiple agents
    def create_a2a_tools(self):
        print("Creating A2A tools...")

        for agent_type,connection_name in self.a2a_connections.items():
            try:
                #Retrieve existing project connection
                connection=self.project_client.connections.get(connection_name)

                #create A2A tool
                a2a_tool= A2ATool(
                    a2a_version=A2AProtocolVersion.V1_0,
                    project_connection_id=connection.id
                )
                self.a2a_tools.append(a2a_tool)
                print(f"Connected {agent_type} using {connection_name}")
            except Exception:
                print(f"Failed to load connection:{connection_name}")
                raise

        return self.a2a_tools


    #Create Main Agent 
    def create_trading_agent(self):
        print("Creating Trading Assistant...")

        #Create tools
        tools=self.create_a2a_tools()

        #create agent 
        self.agent = self.project_client.agents.create_version(
            agent_name=self.agent_name,
            definition=PromptAgentDefinition(
                model=self.model_deployment_name,
                instructions=self.developer_instructions.main_agent_instruction,
                tools=tools
            ),

        )
        print("Trading Assistant created successfully")
        print("==========Agent Details==========")
        print(f"Agent_Name: {self.agent.name}; Agent_ID: {self.agent.id}; Agent_version: {self.agent.version}")
        print(f"Connected A2A Agents: {len(tools)}")

        return self.agent

    #close clients
    def close(self):
        self.project_client.close()

TradingAssistant().create_trading_agent()