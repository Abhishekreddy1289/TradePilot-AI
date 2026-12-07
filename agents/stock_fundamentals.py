import os
import finnhub
import sys
from azure.ai.projects import AIProjectClient
from azure.identity import InteractiveBrowserCredential
from azure.ai.projects.models import (
    PromptAgentDefinition,
    FunctionTool,
    Tool
)

sys.path.append(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
from dotenv import load_dotenv
from instructions import DeveloperInstructions

load_dotenv()

class StockFundamentalsAssistant:
    def __init__(self):
        self.stock_fundamentals_agent_name="stock-fundamentals-assistant"
        self.finnhub_api_key=os.getenv("FINNHUB_API_KEY")
        self.project_endpoint=os.getenv("PROJECT_ENDPOINT")
        self.model_deployment_name=os.getenv("MODEL_DEPLOYMENT_NAME")

        self.project_client=AIProjectClient(
            endpoint=self.project_endpoint,
            credential=InteractiveBrowserCredential()
        )

        self.finnhub_client=finnhub.Client(api_key=self.finnhub_api_key)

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
        

    def get_stock_fundamentals_tools(self):
        symbol_lookup_tool = FunctionTool(
            name="get_symbol_lookup",
            description=(
                "Search for stock ticker symbols using a company name, stock name, "
                "or keyword. Use this tool when the user mentions a company but "
                "does not provide its exact stock ticker symbol. "
                "Returns matching stock instruments with company description, "
                "display symbol, ticker symbol, and instrument type. "
                "If multiple exchange listings are returned, identify the correct "
                "listing using the user's country or exchange context. "
                "Do not arbitrarily select the first matching symbol. "
                "Use the selected ticker symbol for subsequent stock quote, "
                "fundamentals, and historical market data requests. "
                "Supports pagination with a maximum of 5 results per call."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": (
                            "Company name, stock name, or search keyword. "
                            "Examples: Apple, Microsoft, Tesla, Reliance."
                        )
                    },
                    "limit": {
                        "type": "integer",
                        "description": (
                            "Maximum number of matching stock records to return. "
                            "Minimum: 1, Maximum: 5. Default: 5."
                        ),
                        "default": 5,
                        "minimum": 1,
                        "maximum": 5
                    },
                    "offset": {
                        "type": "integer",
                        "description": (
                            "Starting position for retrieving matching results. "
                            "Use the next_offset value from the previous response "
                            "to retrieve the next page. Default: 0."
                        ),
                        "default": 0,
                        "minimum": 0
                    }
                },
                "required": ["name"],
                "additionalProperties": False
            },
            # strict=True
        )

        list_supported_stocks_tool = FunctionTool(
            name="get_list_supported_stocks",
            description=(
                "Retrieve supported stock ticker symbols listed on a specific "
                "country's stock exchange. Use this tool when the user wants to "
                "discover available stocks in a country or exchange. "
                "Supports filtering by exchange MIC, security type, and currency. "
                "Returns a limited list of ticker symbols with pagination. "
                "Use get_symbol_lookup when searching for a specific company "
                "by its name. Do not retrieve the complete exchange stock list "
                "in a single call. Use next_offset to retrieve additional results."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "exchange": {
                        "type": "string",
                        "description": (
                            "Required exchange country code. "
                            "Examples: US, UK, IN."
                        )
                    },
                    "mic": {
                        "type": ["string", "null"],
                        "description": (
                            "Optional Market Identifier Code (MIC) to filter "
                            "stocks by a specific exchange. "
                            "Examples: XNAS, XNYS, XNGS."
                        )
                    },
                    "security_type": {
                        "type": ["string", "null"],
                        "description": (
                            "Optional instrument type filter. "
                            "Example: Common Stock."
                        )
                    },
                    "currency": {
                        "type": ["string", "null"],
                        "description": (
                            "Optional trading currency filter. "
                            "Examples: USD, GBP, INR."
                        )
                    },
                    "limit": {
                        "type": "integer",
                        "description": (
                            "Maximum number of stock symbols to return. "
                            "Minimum: 1, Maximum: 100. Default: 20."
                        ),
                        "minimum": 1,
                        "maximum": 100
                    },
                    "offset": {
                        "type": "integer",
                        "description": (
                            "Starting position for pagination. "
                            "Use next_offset from the previous response "
                            "to retrieve the next page. Default: 0."
                        ),
                        "minimum": 0
                    }
                },
                "required": [
                    "exchange",
                    "mic",
                    "security_type",
                    "currency",
                    "limit",
                    "offset"
                ],
                "additionalProperties": False
            },
            # strict=True
        )
        
        market_status_tool = FunctionTool(
            name="get_market_status",
            description=(
                "Retrieve the current trading market status for a specified stock exchange. "
                "Use this tool when the user asks whether a stock market is open or closed, "
                "whether pre-market, regular, after-hours, or overnight trading is active, "
                "or asks about the current market session. "
                "Returns exchange name, regular market open status, trading session, "
                "session description, holiday information, exchange timezone, "
                "and response timestamp. "
                "Interpret is_open and session separately. "
                "A closed regular market does not necessarily mean that extended-hours "
                "trading is unavailable or that the exchange is on holiday. "
                "Always use the returned exchange timezone when communicating market timings."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "exchange": {
                        "type": "string",
                        "description": (
                            "Required exchange country code. "
                            "Examples: US, UK, IN."
                        )
                    }
                },
                "required": ["exchange"],
                "additionalProperties": False
            },
            # strict=True
        )

        market_holidays_tool = FunctionTool(
            name="get_market_holidays",
            description=(
                "Retrieve the trading holiday calendar for a specified stock exchange. "
                "Use this tool when the user asks about stock market holidays, "
                "upcoming exchange holidays, past market holidays, or whether the "
                "market will be closed on a particular date. "
                "Returns exchange holiday information, including holiday names, "
                "dates, trading hours or session information, and timezone "
                "when provided by the API. "
                "Use the returned holiday dates to determine scheduled market closures. "
                "Consider the exchange timezone when interpreting dates. "
                "Do not assume every holiday results in a full-day market closure. "
                "Do not confuse weekends with official exchange holidays. "
                "Never invent holiday dates or trading schedules."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "exchange": {
                        "type": "string",
                        "description": (
                            "Required exchange country code for retrieving "
                            "the market holiday calendar. "
                            "Examples: US, UK, IN."
                        )
                    }
                },
                "required": ["exchange"],
                "additionalProperties": False
            },
            # strict=True
        )
        return [symbol_lookup_tool,list_supported_stocks_tool,market_status_tool,market_holidays_tool]


    def get_stock_fundamentals_agent(self):
        print("Creating Stock Fundamentals Agent...")
        try:
            tools=self.get_stock_fundamentals_tools()
            agent=self.project_client.agents.create_version(
                agent_name=self.stock_fundamentals_agent_name,
                definition=PromptAgentDefinition(
                    model=self.model_deployment_name,
                    instructions=DeveloperInstructions().stock_fundamental_agent_instruction,
                    tools=tools,
                )
            )
            print("Agent Created Sucessfully...")
            print(f"Agent_Name:{agent.name}; Agent_ID:{agent.id}; Agent_version:{agent.version}")

            return f"Agent_Name:{agent.name}; Agent_ID:{agent.id}; Agent_version:{agent.version}"
        except Exception as e:
            print(f"Failed to create stock_fundamental_agent:{e}")
            raise

    def execute_stock_tool(self, tool_name: str, arguments: dict):
        tool_mapping = {
            "get_symbol_lookup": self.get_symbol_lookup,
            "get_list_supported_stocks": self.get_list_supported_stocks,
            "get_market_status": self.get_market_status,
            "get_market_holidays": self.get_market_holidays
        }

        tool_function = tool_mapping.get(tool_name)

        if tool_function is None:
            return {
                "error": f"Unknown tool: {tool_name}"
            }

        try:
            print(f"Executing Tool: {tool_name}")
            print(f"Arguments: {arguments}")

            result = tool_function(**arguments)

            print(f"Tool Result: {result}")

            return result

        except Exception as e:
            print(f"Tool Execution Error: {e}")

            return {
                "error": str(e),
                "tool_name": tool_name
            }

# StockFundamentalsAssistant().get_stock_fundamentals_agent()