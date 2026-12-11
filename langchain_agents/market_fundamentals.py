import os
import finnhub
import sys
from azure.identity import InteractiveBrowserCredential
from langchain_core.tools import tool
from langchain.agents import create_agent
from langchain_azure_ai.chat_models import AzureAIOpenAIApiChatModel
from langchain_core.tools import StructuredTool
from langchain_core.messages import AIMessageChunk,AIMessage,ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
sys.path.append(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
from dotenv import load_dotenv
from instructions import DeveloperInstructions
from services.middlewares import create_news_context_middleware

load_dotenv()

class FundamentalsAssistant:
    def __init__(self):
        self.finnhub_api_key=os.getenv("FINNHUB_API_KEY")
        self.project_endpoint=os.getenv("PROJECT_ENDPOINT")
        self.model_deployment_name=os.getenv("MODEL_DEPLOYMENT_NAME")
        self.finnhub_client=finnhub.Client(api_key=self.finnhub_api_key)
        if not self.project_endpoint or not self.model_deployment_name:
            raise ValueError("Missing Azure Project Endpoint and Model Deployment Name")
        self.llm = AzureAIOpenAIApiChatModel(
            project_endpoint=self.project_endpoint,
            credential=InteractiveBrowserCredential(),
            model=self.model_deployment_name,
            use_responses_api=False
        )
        self.fundamentals_agent=self.get_fundamentals_agent()

    def get_symbol_lookup(self,name:str, limit:int=5, offset:int=0):
        """
        Searches for stock ticker symbols using a company name, stock name, or keyword.

        Args:
            name (str): Company name or search keyword (e.g., Apple, Microsoft, Tesla).
            limit (int): Maximum results per request (default 5, maximum 5).
            offset (int): Starting index for pagination (default 0).

        Returns:
            dict: Matching stock instruments containing total_count, returned_count,
                symbols, has_more, and next_offset.

        Agent Instructions:
            - Use when the user provides a company name but not its ticker symbol.
            - Compare company descriptions, ticker symbols, and instrument types.
            - Consider the requested country or stock exchange.
            - Never arbitrarily select the first matching symbol.
            - Ask for clarification if multiple exchange listings are possible.
            - Use the selected ticker for subsequent market data and news requests.
            - Use pagination only when necessary.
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

            #Return a normal tool result instend of raising an exception
            return {
                "status": "error",
                "tool": "get_symbol_lookup",
                "error_type": type(e).__name__,
                "status_code": status_code,
                "retryable": status_code == 429 or (
                    isinstance(status_code,int) and status_code >= 500
                ),
                "message": (
                    "Finnhub rejected the Symbol Lookup request."
                    "Check API subscription and endpoint permissions."
                    if status_code == 403
                    else "Unable to retrieve symbol"
                )
            }

    def get_list_supported_stocks(
        self,
        exchange: str,
        mic: str | None = None,
        security_type: str | None = None,
        currency: str | None = None,
        limit: int = 20,
        offset: int = 0
    ):
        """
        Retrieve supported stock symbols listed on a particular exchange.

        Use this function when the user wants to:
        - Discover supported stocks in a country or exchange.
        - Get a list of available stock ticker symbols.
        - Filter stocks by exchange MIC, security type, or currency.

        Args:
            exchange (str): Required exchange country code.
                            Examples: "US", "UK", "IN".

            mic (str, optional): Market Identifier Code (MIC) to filter
                                stocks by a specific exchange.
                                Examples: "XNAS", "XNYS", "XNGS".

            security_type (str, optional): Filter by instrument type.
                                        Example: "Common Stock".

            currency (str, optional): Filter by trading currency.
                                    Examples: "USD", "GBP", "INR".

            limit (int, optional): Maximum number of symbols to return.
                                Default: 20, Maximum: 100.

            offset (int, optional): Starting position for pagination.
                                    Default: 0.

        Returns:
            dict: A compact response containing:
                - total_count: Total matching stocks.
                - returned_count: Number of symbols returned.
                - symbols: List of stock ticker symbols.
                - has_more: Whether additional results are available.
                - next_offset: Offset for retrieving the next page.

        Important:
            - Never return the complete exchange stock list in a single call.
            - Return only ticker symbols, not unnecessary stock metadata.
            - Use pagination for large result sets.
            - Use symbol_lookup when searching for a particular company.
        """
        try:
            if not exchange or not exchange.strip():
                raise ValueError("Exchange is required.")
            limit=max(1,min(limit,100))
            offset=max(0,offset)

            stocks = self.finnhub_client.stock_symbols(
                exchange=exchange.strip().upper(),
                mic=mic,
                security_type=security_type,
                currency=currency
            )

            #Extract only ticker symbols
            symbols = [stock["symbol"] for stock in stocks if stock.get("symbol")]
            #Total stocks
            total_count=len(symbols)

            #Apply pagination
            paginated_symbols = symbols[offset:offset + limit]
            next_offset = offset + len(paginated_symbols)

            return {
                "total_count":total_count,
                "returned_count": len(paginated_symbols),
                "stocks" : paginated_symbols,
                "has_more":next_offset < total_count,
                "next_offset" : next_offset if next_offset < total_count else None
            }
        except Exception as e:
            status_code = getattr(e, "status_code", None)
            print("\n========== FINNHUB TOOL ERROR ==========")
            print("Tool: get_list_supported_stocks")
            print("Error:", repr(e))
            print("Status Code:", status_code)
            print("========================================\n")

            # Return a normal tool result instead of raising an exception.
            return {
                "status": "error",
                "tool": "get_list_supported_stocks",
                "error_type": type(e).__name__,
                "status_code": status_code,
                "retryable": status_code == 429 or (
                    isinstance(status_code, int) and status_code >= 500
                ),
                "message": (
                    "Finnhub rejected the list supported stock request. "
                    "Check API subscription and endpoint permissions."
                    if status_code == 403
                    else "Unable to retrieve list."
                )
            }

    def get_market_status(self, exchange: str) -> dict:
        """
        Retrieve the current trading market status for a specified exchange.

        Use this function when the user asks:
        - Is the stock market currently open or closed?
        - Is the market in pre-market or after-hours trading?
        - Is today a trading holiday?
        - What is the current trading session?
        - What is the exchange's local timezone?

        Args:
            exchange (str): Exchange country code.
                            Examples: "US", "UK", "IN".

        Returns:
            dict: Market status information containing:
                - exchange (str): Exchange country code.
                - is_open (bool): Whether the regular market is open.
                - session (str | None): Current trading session.
                - session_description (str): Human-readable session status.
                - holiday (str | None): Holiday name, if applicable.
                - timezone (str): Exchange timezone.
                - timestamp (int): Unix timestamp from Finnhub.

        Agent Instructions:
            - Use is_open to determine whether the regular market is open.
            - Use session to identify the current trading session.
            - Pre-market and after-hours are extended trading sessions,
            not regular market hours.
            - A closed market does not necessarily mean a holiday.
            - Never assume trading is unavailable when is_open is false.
            - Use the returned timezone when communicating market timings.
        """
        try:
            if not exchange or not exchange.strip():
                raise ValueError("Exchange is required.")

            status= self.finnhub_client.market_status(exchange=exchange.strip().upper())
            if not status:
                return {
                    "exchange": exchange.strip().upper(),
                    "error":"Market status information is unavailable."
                }

            is_open=status.get("isOpen")
            session=status.get("session")
            holiday=status.get("holiday")

            #Interpret the current trading session
            session_descriptions = {
                "pre-market" : "Regular market is closed. Pre-market session is active.",
                "regular":"Regular trading session is currently active.",
                "after-hours":"Regular market is closed. After-hours session is active.",
                "overnight": "Exchange is currently in the overnight trading session."
            }
            if session in session_descriptions:
                session_description=session_descriptions[session]
            elif is_open is True:
                session_description = "Market is currently open."
            elif holiday:
                session_description = f"Market is closed due to a holiday: {holiday}."
            else:
                session_description = "Market is currently closed or session information is unavailable."

            return {
                "exchange" : status.get("exchange",exchange.upper()),
                "is_open":is_open,
                "session":session,
                "session_description":session_description,
                "holiday":holiday,
                "timezone":status.get("timezone"),
                "timestamp":status.get("t")
            }
        except Exception as e:
            status_code = getattr(e, "status_code", None)
                
            print("\n========== FINNHUB TOOL ERROR ==========")
            print("Tool: get_market_status")
            print("Error:", repr(e))
            print("Status Code:", status_code)
            print("========================================\n")

            # Return a normal tool result instead of raising an exception.
            return {
                "status": "error",
                "tool": "get_market_status",
                "error_type": type(e).__name__,
                "status_code": status_code,
                "retryable": status_code == 429 or (
                    isinstance(status_code, int) and status_code >= 500
                ),
                "message": (
                    "Finnhub rejected the market status request. "
                    "Check API subscription and endpoint permissions."
                    if status_code == 403
                    else "Unable to retrieve market status."
                )
            }

    def get_market_holidays(self,exchange:str) -> dict:
        """
        Retrieve the list of trading holidays for a specified stock exchange.

        Use this function when the user asks:
        - What are the stock market holidays?
        - Is the stock market closed on a particular date?
        - What are the upcoming trading holidays?
        - Show the US stock market holiday calendar.
        - When will the stock market reopen after a holiday?

        Args:
            exchange (str): Exchange country code.
                            Examples: "US", "UK", "IN".

        Returns:
            dict: A response containing the exchange holiday information:
                - exchange (str): Exchange country code.
                - timezone (str): Exchange timezone, if provided.
                - data (list): List of market holidays, where each record
                may contain:
                    - eventName (str): Holiday or market event name.
                    - atDate (str): Holiday date.
                    - tradingHour (str): Trading hours or session information,
                                        if provided.

        Agent Instructions:
            - Use this function when the user asks about exchange holidays.
            - Use the returned dates to identify market closures.
            - Consider the exchange timezone when interpreting dates.
            - Do not assume that every holiday results in a full-day closure.
            - If the user asks about a specific date, compare it with
            the returned holiday dates.
            - Do not invent holiday dates or trading schedules.
            - Do not confuse market holidays with weekends.

        Examples:
            - "Show US stock market holidays."
            - "Is the US market closed on Christmas?"
            - "What are the upcoming Indian stock market holidays?"
        """
        try:
            if not exchange or not exchange.strip():
                raise ValueError("Exchange is required.")
            response= self.finnhub_client.market_holiday(exchange=exchange.strip().upper())

            return response
        except Exception as e:
            status_code = getattr(e, "status_code", None)
                
            print("\n========== FINNHUB TOOL ERROR ==========")
            print("Tool: get_market_holidays")
            print("Error:", repr(e))
            print("Status Code:", status_code)
            print("========================================\n")

            # Return a normal tool result instead of raising an exception.
            return {
                "status": "error",
                "tool": "get_market_holidays",
                "error_type": type(e).__name__,
                "status_code": status_code,
                "retryable": status_code == 429 or (
                    isinstance(status_code, int) and status_code >= 500
                ),
                "message": (
                    "Finnhub rejected the market holidays request. "
                    "Check API subscription and endpoint permissions."
                    if status_code == 403
                    else "Unable to retrieve market holidays."
                )
            }
        


    def get_fundamentals_agent(self):
        print("Creating Stock Fundamentals Agent...")
        try:
            tools=[
                StructuredTool.from_function(
                    func=self.get_symbol_lookup,
                    name="get_symbol_lookup",
                    description="""
                    Search for stock ticker symbols using a company name or keyword.

                    Use this tool whenever the user provides a company name
                    without an exact stock ticker.

                    Examples:
                    - Apple -> AAPL
                    - Microsoft -> MSFT
                    - Tesla -> TSLA
                    - Reliance Industries -> Search and resolve the appropriate listing.

                    Inspect the returned symbols and descriptions.
                    Do not blindly select the first result.
                    Ask for clarification if multiple exchange listings are ambiguous.
                    """
                ),
                StructuredTool.from_function(
                    func=self.get_list_supported_stocks,
                    name="get_list_supported_stocks",
                    description="""
                    Retrieve supported stock symbols listed on a particular exchange.
            
                    Use this function when the user wants to:
                    - Discover supported stocks in a country or exchange.
                    - Get a list of available stock ticker symbols.
                    - Filter stocks by exchange MIC, security type, or currency.
            
                    Args:
                        exchange (str): Required exchange country code.
                                        Examples: "US", "UK", "IN".
            
                        mic (str, optional): Market Identifier Code (MIC) to filter
                                            stocks by a specific exchange.
                                            Examples: "XNAS", "XNYS", "XNGS".
            
                        security_type (str, optional): Filter by instrument type.
                                                    Example: "Common Stock".
            
                        currency (str, optional): Filter by trading currency.
                                                Examples: "USD", "GBP", "INR".
            
                        limit (int, optional): Maximum number of symbols to return.
                                            Default: 20, Maximum: 100.
            
                        offset (int, optional): Starting position for pagination.
                                                Default: 0.
            
                    Returns:
                        dict: A compact response containing:
                            - total_count: Total matching stocks.
                            - returned_count: Number of symbols returned.
                            - symbols: List of stock ticker symbols.
                            - has_more: Whether additional results are available.
                            - next_offset: Offset for retrieving the next page.
            
                    Important:
                        - Never return the complete exchange stock list in a single call.
                        - Return only ticker symbols, not unnecessary stock metadata.
                        - Use pagination for large result sets.
                        - Use symbol_lookup when searching for a particular company.
                    """
                ),
                StructuredTool.from_function(
                    func=self.get_market_holidays,
                    name="get_market_holidays",
                    description="""
                Retrieve the list of trading holidays for a specified stock exchange.
        
                Use this function when the user asks:
                - What are the stock market holidays?
                - Is the stock market closed on a particular date?
                - What are the upcoming trading holidays?
                - Show the US stock market holiday calendar.
                - When will the stock market reopen after a holiday?
        
                Args:
                    exchange (str): Exchange country code.
                                    Examples: "US", "UK", "IN".
        
                Returns:
                    dict: A response containing the exchange holiday information:
                        - exchange (str): Exchange country code.
                        - timezone (str): Exchange timezone, if provided.
                        - data (list): List of market holidays, where each record
                        may contain:
                            - eventName (str): Holiday or market event name.
                            - atDate (str): Holiday date.
                            - tradingHour (str): Trading hours or session information,
                                                if provided.
        
                Agent Instructions:
                    - Use this function when the user asks about exchange holidays.
                    - Use the returned dates to identify market closures.
                    - Consider the exchange timezone when interpreting dates.
                    - Do not assume that every holiday results in a full-day closure.
                    - If the user asks about a specific date, compare it with
                    the returned holiday dates.
                    - Do not invent holiday dates or trading schedules.
                    - Do not confuse market holidays with weekends.
        
                Examples:
                    - "Show US stock market holidays."
                    - "Is the US market closed on Christmas?"
                    - "What are the upcoming Indian stock market holidays?"
                """
                ),
                StructuredTool.from_function(
                    func=self.get_market_status,
                    name="get_market_status",
                    description="""
                Retrieve the current trading market status for a specified exchange.

                Use this function when the user asks:
                - Is the stock market currently open or closed?
                - Is the market in pre-market or after-hours trading?
                - Is today a trading holiday?
                - What is the current trading session?
                - What is the exchange's local timezone?

                Args:
                    exchange (str): Exchange country code.
                                    Examples: "US", "UK", "IN".

                Returns:
                    dict: Market status information containing:
                        - exchange (str): Exchange country code.
                        - is_open (bool): Whether the regular market is open.
                        - session (str | None): Current trading session.
                        - session_description (str): Human-readable session status.
                        - holiday (str | None): Holiday name, if applicable.
                        - timezone (str): Exchange timezone.
                        - timestamp (int): Unix timestamp from Finnhub.

                Agent Instructions:
                    - Use is_open to determine whether the regular market is open.
                    - Use session to identify the current trading session.
                    - Pre-market and after-hours are extended trading sessions,
                    not regular market hours.
                    - A closed market does not necessarily mean a holiday.
                    - Never assume trading is unavailable when is_open is false.
                    - Use the returned timezone when communicating market timings.
                """
                )
            ]

            #Conversation persistence
            checkpointer = InMemorySaver()

            #Conversation context management
            context_middleware=create_news_context_middleware(max_tokens=4000)
            agent=create_agent(
                model=self.llm,
                system_prompt=DeveloperInstructions().stock_fundamental_agent_instruction,
                tools=tools,
                checkpointer=checkpointer,
                middleware=[
                    context_middleware
                ]
            )
            print("Agent Created Sucessfully...")

            return agent
        except Exception as e:
            print(f"Failed to create stock_fundamental_agent:{e}")
            raise

    def execute_fundamentals_agent(self, query: str, thread_id:str):
        try:
            
            response = self.fundamentals_agent.invoke(
                {
                    "messages": [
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
                print("Content:",message.content)
                if hasattr(message,"tool_calls"):
                    print("Tool calls:", message.tool_calls)
            print("+"*57)

            return response["messages"][-1].content

        except Exception as e:

            return {
                "error": str(e)
            }

    def execute_fundamentals_agent_stream(self, query:str, thread_id:str):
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

            for chunk in self.fundamentals_agent.stream(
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
                
            