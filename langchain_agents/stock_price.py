import os
import sys
import finnhub
from langchain_azure_ai.chat_models import AzureAIOpenAIApiChatModel
from langchain_core.tools import StructuredTool
from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver
from azure.identity import InteractiveBrowserCredential
from langchain_core.messages import AIMessageChunk,AIMessage,ToolMessage
from dotenv import load_dotenv

sys.path.append(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

from instructions import DeveloperInstructions
from services.middlewares import create_news_context_middleware

load_dotenv()

class StockPriceAssistant:
    def __init__(self):
        self.project_endpoint=os.getenv("PROJECT_ENDPOINT")
        self.model_deployment_name=os.getenv("MODEL_DEPLOYMENT_NAME")
        self.finnhub_client=finnhub.Client(api_key=os.getenv("FINNHUB_API_KEY"))
        if not self.project_endpoint or not self.model_deployment_name:
            raise ValueError("Missing Azure Project Endpoint and Model Deployment Name")
        self.llm = AzureAIOpenAIApiChatModel(
            project_endpoint=self.project_endpoint,
            credential=InteractiveBrowserCredential(),
            model=self.model_deployment_name,
            use_responses_api=False
        )
        self.stock_price_agent= self.get_stock_price_agent()

    def get_symbol_lookup(self,name:str, limit:int=5, offset:int=0):
            """
            Search for stock ticker symbols using a company name or keyword.

            Use this function when the user mentions a company but does not know its stock symbol.

            Args:
                name (str): Company name or keyword.
                limit (int): Maximum number of results (default: 5, max: 5).
                offset (int): Starting position for results (default: 0).

            Returns:
                dict: Matching stock details, including company name, ticker symbol,
                    stock type, and pagination information.
            """
            try:
                if not name or not name.strip():
                    raise ValueError("Stock/product Name is required")
                limit = max(1,min(limit,5))
                offset = max(0,offset)
                response=self.finnhub_client.symbol_lookup(query=name.strip())
                total_count = response["count"]
                symbols=response["result"]
        
                #Apply pagination
                paginated_symbols = symbols[offset:offset + limit]
                next_offset = offset + len(paginated_symbols)
        
                return {
                    "total_count":total_count,
                    "returned_count":len(paginated_symbols),
                    "symbols":paginated_symbols,
                    "has_more": next_offset < total_count,
                    "next_offset" : next_offset if next_offset < total_count else None
                }
            except Exception as e:
                status_code = getattr(e, "status_code", None)
                
                print("\n========== FINNHUB TOOL ERROR ==========")
                print("Tool: get_symbol_lookup")
                print("Error:", repr(e))
                print("Status Code:", status_code)
                print("========================================\n")
    
                # Return a normal tool result instead of raising an exception.
                return {
                    "status": "error",
                    "tool": "get_symbol_lookup",
                    "error_type": type(e).__name__,
                    "status_code": status_code,
                    "retryable": status_code == 429 or (
                        isinstance(status_code, int) and status_code >= 500
                    ),
                    "message": (
                        "Finnhub rejected the symbol lookup request. "
                        "Check API subscription and endpoint permissions."
                        if status_code == 403
                        else "Unable to retrieve symbol."
                    )
                }
    
    def get_company_profile(self,symbol:str, isin:str | None= None, cusip:str | None= None) -> dict:
        """
        Retrieve company profile and basic information using a stock ticker, ISIN, or CUSIP.

        Use this function when the user asks about company details, such as company name, country, exchange, industry, website, IPO date, or market capitalization.

        Args:
            symbol (str): Company stock ticker (e.g., AAPL, MSFT).
            isin (str | None): Optional ISIN number.
            cusip (str | None): Optional CUSIP number.

        Returns:
            dict: Company details, including name, country, exchange, industry,
                market capitalization, shares outstanding, website, and contact information.
        """
        try:
            if not symbol or not symbol.strip():
                raise ValueError("Symbol is required")
            company_details=self.finnhub_client.company_profile2(symbol=symbol.strip().upper(),isin=isin,cusip=cusip)
            return company_details
        except Exception as e:
            status_code = getattr(e, "status_code", None)
                
            print("\n========== FINNHUB TOOL ERROR ==========")
            print("Tool: get_company_profile")
            print("Error:", repr(e))
            print("Status Code:", status_code)
            print("========================================\n")

            # Return a normal tool result instead of raising an exception.
            return {
                "status": "error",
                "tool": "get_company_profile",
                "error_type": type(e).__name__,
                "status_code": status_code,
                "retryable": status_code == 429 or (
                    isinstance(status_code, int) and status_code >= 500
                ),
                "message": (
                    "Finnhub rejected the Company Profile request. "
                    "Check API subscription and endpoint permissions."
                    if status_code == 403
                    else "Unable to retrieve Company details."
                )
            }

    def get_company_basic_financials(self,symbol:str) -> dict:
        """
        Retrieve key financial and market metrics for a company using its stock ticker.

        Use this function when the user asks about financial ratios, stock volatility, 52-week high/low, trading volume, returns, or company valuation.

        Args:
            symbol (str): Stock ticker symbol (e.g., AAPL, MSFT, GOOGL).

        Returns:
            dict: Available financial and market metrics, including valuation,
                profitability, liquidity, trading, and performance details.
        """
        try:
            if not symbol or symbol.strip():
                raise ValueError("Stock ticker symbol required")
            response = self.finnhub_client.company_basic_financials(symbol=symbol.strip().upper(),metric="all")
            return {
                "symbol":symbol,
                "metric":response.get("metric",{}) if response else {}
            }
        except Exception as e:
            status_code = getattr(e, "status_code", None)
            
            print("\n========== FINNHUB TOOL ERROR ==========")
            print("Tool: get_company_basic_financials")
            print("Error:", repr(e))
            print("Status Code:", status_code)
            print("========================================\n")

            # Return a normal tool result instead of raising an exception.
            return {
                "status": "error",
                "tool": "get_company_basic_financials",
                "error_type": type(e).__name__,
                "status_code": status_code,
                "retryable": status_code == 429 or (
                    isinstance(status_code, int) and status_code >= 500
                ),
                "message": (
                    "Finnhub rejected the Company Basic Financials request. "
                    "Check API subscription and endpoint permissions."
                    if status_code == 403
                    else "Unable to retrieve Company Basic Financial details."
                )
            }

    def get_real_time_quote(self,symbol:str) -> dict:
        """
        Retrieve the latest available stock quote using a stock ticker.

        Use this function when the user asks about the current stock price, price changes, percentage changes, daily high/low, opening price, or previous closing price.

        Args:
            symbol (str): Stock ticker symbol (e.g., AAPL, MSFT, GOOGL, TSLA).

        Returns:
            dict: Stock quote containing current price, price change, percentage change,
                day high, day low, opening price, previous close, and timestamp.
        """
        if not symbol or not symbol.strip():
            raise ValueError("Stock ticker symbol is required")
        try:
            response=self.finnhub_client.quote(symbol=symbol.strip().upper())
            return {
                "symbol":symbol,
                "current_price":response.get("c"),
                "change":response.get("d"),
                "percent_change":response.get("dp"),
                "day_high":response.get("h"),
                "day_low":response.get("l"),
                "open_price":response.get("o"),
                "previous_close":response.get("pc"),
                "timestamp":response.get("t")
            }
        except Exception as e:
            status_code = getattr(e, "status_code", None)
            
            print("\n========== FINNHUB TOOL ERROR ==========")
            print("Tool: get_real_time_quote")
            print("Error:", repr(e))
            print("Status Code:", status_code)
            print("========================================\n")

            # Return a normal tool result instead of raising an exception.
            return {
                "status": "error",
                "tool": "get_real_time_quote",
                "error_type": type(e).__name__,
                "status_code": status_code,
                "retryable": status_code == 429 or (
                    isinstance(status_code, int) and status_code >= 500
                ),
                "message": (
                    "Finnhub rejected the  real time quote request. "
                    "Check API subscription and endpoint permissions."
                    if status_code == 403
                    else "Unable to retrieve real time quote."
                )
            }

    def get_stock_price_agent(self):
        print("Creating Stock Fundamentals Agent...")
        try:
            tools=[
                StructuredTool.from_function(
                    func=self.get_symbol_lookup,
                    name="get_symbol_lookup",
                    description="""
                    Search for stock ticker symbols using a company name or keyword.

                    Use this tool when the user mentions a company but does not know its stock ticker.

                    Args:
                        name (str): Company name or keyword.
                        limit (int): Maximum number of results (default: 5, max: 5).
                        offset (int): Starting position for results (default: 0).

                    Returns:
                        dict: Matching stock symbols, company names, stock types, and pagination details.
                    """
                ),
                StructuredTool.from_function(
                    func=self.get_company_profile,
                    name="get_company_profile",
                    description="""
                    Retrieve company profile and basic information using a stock ticker, ISIN, or CUSIP.

                    Use this function when the user asks about company details, such as company name, country, exchange, industry, website, IPO date, or market capitalization.

                    Args:
                        symbol (str): Company stock ticker (e.g., AAPL, MSFT).
                        isin (str | None): Optional ISIN number.
                        cusip (str | None): Optional CUSIP number.

                    Returns:
                        dict: Company details, including name, country, exchange, industry,
                            market capitalization, shares outstanding, website, and contact information.
                    """
                ),
                StructuredTool.from_function(
                    func=self.get_company_basic_financials,
                    name="get_company_basic_financials",
                    description="""
                    Retrieve key financial and market metrics for a company using its stock ticker.

                    Use this function when the user asks about financial ratios, stock volatility, 52-week high/low, trading volume, returns, or company valuation.

                    Args:
                        symbol (str): Stock ticker symbol (e.g., AAPL, MSFT, GOOGL).

                    Returns:
                        dict: Available financial and market metrics, including valuation,
                            profitability, liquidity, trading, and performance details.
                    """
                ),
                StructuredTool.from_function(
                    func=self.get_real_time_quote,
                    name="get_real_time_quote",
                    description="""
                    Retrieve the latest available stock quote using a stock ticker.

                    Use this function when the user asks about the current stock price, price changes, percentage changes, daily high/low, opening price, or previous closing price.

                    Args:
                        symbol (str): Stock ticker symbol (e.g., AAPL, MSFT, GOOGL, TSLA).

                    Returns:
                        dict: Stock quote containing current price, price change, percentage change,
                            day high, day low, opening price, previous close, and timestamp.
                    """
                )
            ]

            #Conversation persistence
            checkpointer = InMemorySaver()

            #Conversation context management
            context_middleware= create_news_context_middleware(max_tokens=4000)

            agent = create_agent(
                model= self.llm,
                system_prompt=DeveloperInstructions().stock_price_agent_instruction,
                tools=tools,
                checkpointer=checkpointer,
                middleware=[
                    context_middleware
                ]
            )
            print("Agent create Successfully...!")        

            return agent
        except Exception as e:
            print(f"Failed to create stock_price_agent:{e}")
            raise

    def execute_stock_price_agent(self,query: str, thread_id: str):
            
            try:
                response=self.stock_price_agent.invoke(
                    {
                        "messages":[
                            {
                                "role": "user",
                                "content": query
                            }
                        ]
                    },
                    config={
                        "configurable":{
                            "thread_id":str(thread_id)
                        }
                    }
                )
                print("="*20,"Full Response","="*20)
                for message in response["messages"]:
                    print("Message Type:", type(message).__name__)
                    print("Message ID:", message.id)
                    print("Content:", message.content)
                    if hasattr(message,"tool_calls"):
                        print("Tool calls:",message.tool_calls)
                print("="*57)
    
                return response["messages"][-1].content
            except Exception as e:
                return {
                    "error": str(e)
                }
    
    def execute_stock_price_agent_stream(self, query:str, thread_id:str):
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
            print("\n" + "=" * 20 + " Agent Response " + "=" * 20)
            print()
            full_response = []

            for chunk in self.stock_price_agent.stream(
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

stock_price_agent=StockPriceAssistant()
import uuid

thread_id= uuid.uuid4()

while True:
    user_query = input("Enter you query: ")

    if user_query.lower() in ("exit","quit","bye"):
        print("Goodbye")
        break

    # response= stock_price_agent.execute_news_agent(query=user_query,thread_id=thread_id)
    response= stock_price_agent.execute_news_agent_stream(query=user_query,thread_id=thread_id)
    print("="*20,"Agent Response","="*20)
    print(f"Agent Response: {response}")
    print("="*57)
