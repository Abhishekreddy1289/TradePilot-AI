import os
import finnhub
import sys
from azure.identity import InteractiveBrowserCredential
from langchain_core.tools import tool
from langchain.agents import create_agent
from langchain_azure_ai.chat_models import AzureAIOpenAIApiChatModel
sys.path.append(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
from dotenv import load_dotenv
from instructions import DeveloperInstructions

load_dotenv()

class StockFundamentalsAssistant:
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

    @tool
    def get_symbol_lookup(self,name:str, limit:int=5, offset:int=0):
        """
        Search for stock symbols using a company name, stock name, or keyword.

        Use this function when the user mentions a company or stock name
        but does not provide its exact ticker symbol.

        Examples:
            - Find Apple's stock symbol.
            - Search for Microsoft stock.
            - Find the ticker symbol for Reliance Industries.
            - Look up Tesla's stock ticker.

        Args:
            name (str): Company name, stock name, or search keyword.
                        Examples: "Apple", "Microsoft", "Tesla", "Reliance".

            limit (int): Maximum number of matching stock records to return.
                        Default: 5. Maximum: 5.

            offset (int): Starting position for retrieving search results.
                        Default: 0. Used for pagination.

        Returns:
            dict: A compact JSON response containing:

                - total_count (int): Total number of matching stock symbols.
                - returned_count (int): Number of records returned in this call.
                - symbols (list): Matching stock instruments, where each
                record contains:
                    - description (str): Company or instrument name.
                    - displaySymbol (str): Display ticker symbol.
                    - symbol (str): Stock ticker symbol used in market API calls.
                    - type (str): Instrument type, such as Common Stock.

                - has_more (bool): Indicates whether additional matching
                symbols are available.
                - next_offset (int | None): Offset to retrieve the next
                page of results. None if no more results are available.

        Agent Instructions:
            - Call this function when the exact stock ticker symbol is unknown.
            - Use the returned symbols to identify the correct stock.
            - If multiple symbols are returned, compare their company
            descriptions, ticker symbols, and instrument types.
            - Consider the user's specified country or exchange when
            selecting the appropriate symbol.
            - If multiple exchange listings are possible and the
            exchange is unclear, ask the user for clarification.
            - Never arbitrarily select the first matching symbol.
            - Use the selected symbol for subsequent stock quote,
            fundamentals, and historical market data API calls.
            - Use pagination only when the required stock is not
            available in the current results.

        Example:
            Input:
                name="Apple", limit=5, offset=0

            Output:
                {
                    "total_count": 4,
                    "returned_count": 4,
                    "symbols": [
                        {
                            "description": "APPLE INC",
                            "displaySymbol": "AAPL",
                            "symbol": "AAPL",
                            "type": "Common Stock"
                        }
                    ],
                    "has_more": false,
                    "next_offset": null
                }
        """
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

    
    @tool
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

    @tool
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

    @tool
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
        if not exchange or not exchange.strip():
            raise ValueError("Exchange is required.")
        response= self.finnhub_client.market_holiday(exchange=exchange.strip().upper())

        return response
        


    def get_fundamentals_agent(self):
        print("Creating Stock Fundamentals Agent...")
        try:
            tools=[self.symbol_lookup_tool,self.list_supported_stocks_tool,self.market_status_tool,self.market_holidays_tool]
            agent=create_agent(
                model=self.llm,
                system_prompt=DeveloperInstructions().stock_fundamental_agent_instruction,
                tools=tools
            )
            print("Agent Created Sucessfully...")

            return agent
        except Exception as e:
            print(f"Failed to create stock_fundamental_agent:{e}")
            raise

    def execute_fundamentals_agent(self, query: str):
        try:
            
            response = self.fundamentals_agent.invoke(
                {
                    "messages": [
                        {
                            "role": "user",
                            "content": query
                        }
                    ]
                }
            )
            print(response)

            return response["messages"][-1].content

        except Exception as e:

            return {
                "error": str(e)
            }