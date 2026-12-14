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
    os.path.dirname(os.path.abspath(__name__))
)

from instructions import DeveloperInstructions
from langchain_agents.market_fundamentals import FundamentalsAssistant
from langchain_agents.market_news import NewsAssistant
from langchain_agents.stock_price import StockPriceAssistant
from services.middlewares import create_news_context_middleware
from langchain_agents.trade_ai import Trade

class TradeAssistant(Trade):
    def __init__(self):
        super().__init__()
        self.fundamental_agent=FundamentalsAssistant()
        self.stock_price_agent=StockPriceAssistant()
        self.news_agent=NewsAssistant()
        self.trade_agent = self.get_trade_orchestration_agent()

    def get_trade_orchestration_agent(self):
        try:
            print("Creating Trade Orchestration Agent....")
            tools = [
                StructuredTool.from_function(
                    func=self.fundamental_agent.execute_fundamentals_agent_stream,
                    name="execute_fundamentals_agent_stream",
                    description="""
                    Agent: Stock Market Discovery & Market Status Agent.

                    Input Parameters:
                    - query (str): Natural language query describing the stock discovery,
                    ticker lookup, exchange holiday, or market status information required.

                    Connected Tools:
                    - get_symbol_lookup: Searches for stock symbols using company names or keywords.
                    - get_list_supported_stocks: Retrieves supported stocks based on exchange, MIC, security type, and currency.
                    - get_market_holidays: Retrieves exchange trading holidays.
                    - get_market_status: Checks whether an exchange is open or closed and provides trading session details.

                    Purpose:
                    Handles stock symbol identification, supported stock discovery,
                    exchange holiday information, and current market status queries.
                    """
                ),

                StructuredTool.from_function(
                    func=self.stock_price_agent.execute_stock_price_agent_stream,
                    name="execute_stock_price_agent_stream",
                    description="""
                    Agent: Stock Market Research Agent.

                    Input Parameters:
                    - query (str): Natural language query describing the company profile,
                    stock price, financial metrics, or valuation information required.

                    Connected Tools:
                    - get_symbol_lookup: Identifies the correct stock ticker from a company name.
                    - get_company_profile: Retrieves company details such as name, exchange, industry, country, and market capitalization.
                    - get_company_basic_financials: Retrieves financial ratios, valuation metrics, beta, volatility, and 52-week ranges.
                    - get_real_time_quote: Retrieves the latest available stock price, open, high, low, previous close, and price change.

                    Purpose:
                    Handles company profile research, stock price queries, financial
                    performance metrics, valuation analysis, and market quote information.
                    """
                ),

                StructuredTool.from_function(
                    func=self.news_agent.execute_news_agent_stream,
                    name="execute_news_agent_stream",
                    description="""
                    Agent: Financial News Research Agent.

                    Input Parameters:
                    - query (str): Natural language query describing the company-specific
                    news, general market news, forex, cryptocurrency, or M&A news required,
                    including the requested date range when specified.

                    Connected Tools:
                    - get_symbol_lookup: Identifies the correct stock ticker from a company name.
                    - get_news_date_range: Calculates the requested date range based on days, weeks, months, or years.
                    - get_company_news: Retrieves news articles related to a specific company or stock within a date range.
                    - get_market_news: Retrieves general market, forex, cryptocurrency, and merger and acquisition news.

                    Purpose:
                    Handles company-specific news, overall market developments, currency
                    updates, cryptocurrency news, and merger or acquisition announcements.
                    """
                )
            ]
            checkpointer=InMemorySaver()
            context_middleware= create_news_context_middleware(max_tokens=5000)
            agent=create_agent(
                model=self.llm,
                system_prompt=DeveloperInstructions().main_agent_instruction,
                tools=tools,
                checkpointer=checkpointer,
                middleware=[
                    context_middleware
                ]
            )
            return agent
        except Exception as e:
            print("Failed to create Orchestration Agent...")
            return {
                "Message": "Failed to create Orchestration Agent.",
                "Error":str(e)
            }
    def execute_trade_agent_stream(self,query:str,thread_id:str):

        try:
            config = {
                "configurable":{
                    "thread_id":str(thread_id)
                }
            }
            input_data = {
                "messages":[
                    {
                        "role":"user",
                        "content": query
                    }
                ]
            }
            print("\n" + "=" * 20 + " Agent Response " + "=" * 20)
            print()
            full_response = []

            for chunk in self.trade_agent.stream(
                input_data,
                config=config,
                stream_mode=["messages","updates"],
                version="v2"
            ):
                # 1. MODEL TOKEN STREAMING
                if chunk["type"] == "messages":

                    token,metadata = chunk["data"]

                    #Sream generated text
                    if (
                        isinstance(token, AIMessageChunk)
                        and metadata.get("langgraph_node") == "model"
                    ):
                        text = token.text

                        if text:
                            print(text, end="",flush=True)
                            full_response.append(text)

                # 2. AGENT AND TOOL EXECUTION UPDATES
                elif chunk["type"] == "updates":
                    updates = chunk["data"]
                    for node_name, node_update in updates.items():
                        messages = node_update.get("messages",[])

                        for message in messages:

                            #AI MODEL TOOL CALL
                            if isinstance(message,AIMessage):
                                if message.tool_calls:
                                    print("\n\n" + "-" *60)
                                    print("AI MODEL: TOOL CALL")
                                    print("-" * 60)

                                    for tool_call in message.tool_calls:
                                        print("Tool Name:",tool_call["name"])
                                        print("Tool Arguments:")
                                        print(tool_call["args"])
                                        print("Tool Call ID:", tool_call["id"])

                            # TOOL RESPONSE
                            elif isinstance(message,ToolMessage):
                                print("\n\n" + "-" *60)
                                print("TOOL EXECUTION RESULT")
                                print("-" * 60)

                                print("Tool Name:", message.name)
                                print("Tool Call ID:", message.tool_call_id)
                                print("Tool Response:")
                                print(message.content)

                                print("-"*60)

            print("\n\n" + "=" * 70)
            print("FINAL RESPONSE")
            print("=" * 70)
            return "".join(full_response)
        except Exception as e:
            print(f"\nAgent execution failed: {e}")
            return {"error": str(e)}


    def execute_trade_stream(self, query: str, thread_id: str):

        try:
            config = {
                "configurable": {
                    "thread_id": str(thread_id)
                }
            }

            input_data = {
                "messages": [
                    {
                        "role": "user",
                        "content": query
                    }
                ]
            }

            for chunk in self.trade_agent.stream(
                input_data,
                config=config,
                stream_mode=["messages", "updates"],
                version="v2"
            ):

                # 1. Stream generated model tokens
                if chunk["type"] == "messages":

                    token, metadata = chunk["data"]

                    if (
                        isinstance(token, AIMessageChunk)
                        and metadata.get("langgraph_node") == "model"
                    ):
                        text = token.text

                        if text:
                            yield text

                # 2. Log agent and tool execution details
                elif chunk["type"] == "updates":

                    updates = chunk["data"]

                    for node_name, node_update in updates.items():

                        messages = node_update.get("messages", [])

                        for message in messages:

                            if isinstance(message, AIMessage):

                                if message.tool_calls:
                                    print("\nAI MODEL: TOOL CALL")

                                    for tool_call in message.tool_calls:
                                        print("Tool Name:", tool_call["name"])
                                        print("Tool Arguments:", tool_call["args"])
                                        print("Tool Call ID:", tool_call["id"])

                            elif isinstance(message, ToolMessage):

                                print("\nTOOL EXECUTION RESULT")
                                print("Tool Name:", message.name)
                                print("Tool Call ID:", message.tool_call_id)
                                print("Tool Response:", message.content)

        except Exception as e:
            print(f"Agent execution failed: {e}")
            raise