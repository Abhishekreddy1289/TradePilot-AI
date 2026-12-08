import os
import sys
import finnhub
from azure.ai.projects import AIProjectClient
from azure.identity import InteractiveBrowserCredential
from azure.ai.projects.models import PromptAgentDefinition,FunctionTool
from dotenv import load_dotenv

sys.path.append(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

from instructions import DeveloperInstructions



load_dotenv()

class StockPriceAssistant:
    def __init__(self):
        self.stock_price_agent_name="stock-price-assistant"
        self.project_endpoint=os.getenv("PROJECT_ENDPOINT")
        self.model_deployment_name=os.getenv("MODEL_DEPLOYMENT_NAME")
        self.project_client=AIProjectClient(
            endpoint=self.project_endpoint,
            credential=InteractiveBrowserCredential()
        )
        self.finnhub_client=finnhub.Client(api_key=os.getenv("FINNHUB_API_KEY"))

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
    
    def get_company_profile(self,symbol:str, isin:str | None= None, cusip:str | None= None) -> dict:
        """
        Retrieve the official company profile and basic identification details
        for a publicly traded company using its stock ticker, ISIN, or CUSIP.

        Use this tool when the user asks about:
        - Company information or company profile.
        - Company name, stock ticker, or country of registration.
        - Stock exchange where the company is listed.
        - Company industry or business sector.
        - Company website or contact information.
        - IPO (Initial Public Offering) date.
        - Market capitalization.
        - Total shares outstanding.
        - Company identification using ticker, ISIN, or CUSIP.

        Parameters:
            symbol (str):
                Stock ticker symbol of the company (e.g., AAPL, MSFT, GOOGL).
                This is the primary identifier used to retrieve the company profile.

            isin (str | None):
                Optional International Securities Identification Number.
                Can be provided when the company needs to be identified using
                its ISIN instead of its ticker symbol.

            cusip (str | None):
                Optional Committee on Uniform Securities Identification Procedures
                identifier. Can be provided when identifying a company using
                its CUSIP number.

        Returns:
            dict: Company profile containing the following information:
                - country: Country associated with the company.
                - currency: Trading currency.
                - exchange: Stock exchange where the company is listed.
                - ipo: Initial Public Offering date.
                - marketCapitalization: Company's market capitalization.
                - name: Official company name.
                - phone: Company contact number.
                - shareOutstanding: Total shares outstanding.
                - ticker: Stock ticker symbol.
                - weburl: Official company website.
                - logo: Company logo URL.
                - finnhubIndustry: Company's industry classification.

        Usage Guidelines:
            - Use this tool to retrieve company-level identification and profile data.
            - Do not use this tool for live stock prices, historical prices,
            financial statements, or technical indicators.
            - Use the returned marketCapitalization and shareOutstanding values
            as reported by the API; do not assume they are real-time values.
            - If the user provides a company name instead of a ticker, identify
            the appropriate ticker before calling this tool.
            - Do not fabricate missing company information.
            - If the API returns an empty response, inform the user that the
            company profile could not be retrieved.
        """
        if not symbol or not symbol.strip():
            raise ValueError("Symbol is required")
        company_details=self.finnhub_client.company_profile2(symbol=symbol.strip().upper(),isin=isin,cusip=cusip)
        return company_details

    def get_company_basic_financials(self,symbol:str) -> dict:
        """
        Retrieve key financial and market metrics for a publicly traded company.

        Use this tool when the user asks about:
        - Current ratio and other financial ratios.
        - Beta and stock volatility.
        - 52-week high and low prices.
        - Average trading volume.
        - Price returns.
        - Profitability and valuation metrics.
        - Other available company financial metrics.

        Args:
            symbol (str): Stock ticker symbol (e.g., AAPL, MSFT, GOOGL).

        Returns:
            dict: Contains the company's available financial metrics,
            including valuation, profitability, liquidity, trading,
            and market performance indicators.

        Note:
            - Returns only the metric section of the Finnhub response.
            - Historical annual and quarterly series data are excluded.
            - Only metrics available from the API are returned.
            - Do not assume all financial metrics are available for every company.
            - Do not fabricate missing metrics.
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
            return {
                "symbol": symbol,
                "error":f"Unable to retrieve financial metrics: {str(e)}"
            }

    def get_real_time_quote(self,symbol:str) -> dict:
        """
        Retrieve the latest available stock quote for a publicly traded company.

        Use this tool when the user asks about:
        - Current or latest available stock price.
        - Today's price change and percentage change.
        - Intraday high and low prices.
        - Today's opening price.
        - Previous closing price.
        - Current stock market quote.

        Args:
            symbol (str):
                Stock ticker symbol (e.g., AAPL, MSFT, GOOGL, TSLA).

        Returns:
            dict: Stock quote containing:
                - symbol: Stock ticker symbol.
                - current_price: Latest available stock price.
                - change: Absolute price change compared to previous close.
                - percent_change: Percentage price change compared to previous close.
                - day_high: Highest trading price of the day.
                - day_low: Lowest trading price of the day.
                - open_price: Opening price of the day.
                - previous_close: Previous trading session's closing price.
                - timestamp: Unix timestamp of the quote.

        Notes:
            - Prices are returned in the stock's trading currency.
            - Quote data availability depends on the Finnhub data feed
            and the relevant exchange's market data permissions.
            - Outside market hours, the latest available quote may represent
            the previous trading session.
            - Do not treat the quote as a guaranteed real-time execution price.
            - Do not fabricate missing values.

        This tool provides stock quote information only. Use other tools
        for historical prices, financial statements, company profiles,
        and technical indicators.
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
            return {
                "symbol":symbol,
                "error":f"Unable to retrieve stock quote: {str(e)}"
            }

    def get_stock_price_tools(self):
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
        company_profile_tool = FunctionTool(
            name="get_company_profile",
            description=(
                "Retrieve the official company profile and identification details "
                "of a publicly traded company using its stock ticker symbol. "
                "Use this tool when the user asks about company information, "
                "company name, country, stock exchange, industry, IPO date, "
                "company website, contact information, market capitalization, "
                "or shares outstanding. "
                "The symbol parameter is the primary identifier. ISIN and CUSIP "
                "can optionally be provided for company identification. "
                "Returns company profile information including name, ticker, "
                "country, currency, exchange, IPO date, market capitalization, "
                "shares outstanding, industry, website, phone, and logo. "
                "Do not use this tool for current stock prices, historical prices, "
                "financial ratios, or detailed financial statements. "
                "If the user provides a company name instead of a ticker, use "
                "the symbol lookup tool first to identify the correct ticker. "
                "Do not fabricate missing company information."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "symbol": {
                        "type": "string",
                        "description": (
                            "Stock ticker symbol of the company. "
                            "Examples: AAPL, MSFT, GOOGL, TSLA."
                        )
                    },
                    "isin": {
                        "type": ["string", "null"],
                        "description": (
                            "Optional International Securities Identification Number "
                            "(ISIN). Use when the company needs to be identified "
                            "using its ISIN."
                        )
                    },
                    "cusip": {
                        "type": ["string", "null"],
                        "description": (
                            "Optional CUSIP identifier. Use when the company needs "
                            "to be identified using its CUSIP number."
                        )
                    }
                },
                "required": ["symbol", "isin", "cusip"],
                "additionalProperties": False
            }
        )

        company_financials_tool = FunctionTool(
            name="get_company_basic_financials",
            description=(
                "Retrieve key financial ratios, valuation indicators, profitability "
                "metrics, growth metrics, liquidity ratios, debt indicators, "
                "dividend information, and stock market statistics for a company. "
                "Use this tool when the user asks about company financial health, "
                "P/E ratio, Forward P/E, PEG ratio, P/B ratio, ROE, ROA, ROI, "
                "profit margins, revenue growth, EPS growth, current ratio, "
                "quick ratio, debt-to-equity ratio, dividend yield, beta, "
                "52-week high or low, or other fundamental financial metrics. "
                "Returns available financial metrics categorized by their "
                "financial purpose. Historical annual and quarterly series "
                "are excluded from the response. "
                "The API may return many metrics, and not all metrics are "
                "available for every company. Interpret each metric according "
                "to its reporting period and unit. "
                "Do not use this tool for live stock prices, company profile "
                "information, or historical price charts. "
                "If the user provides a company name instead of a ticker, "
                "use the symbol lookup tool first. "
                "Do not fabricate missing financial metrics."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "symbol": {
                        "type": "string",
                        "description": (
                            "Stock ticker symbol of the company. "
                            "Examples: AAPL, MSFT, GOOGL, TSLA."
                        )
                    }
                },
                "required": ["symbol"],
                "additionalProperties": False
            }
        )

        real_time_quote_tool = FunctionTool(
            name="get_real_time_quote",
            description=(
                "Retrieve the latest available stock quote and price movement "
                "information for a publicly traded company. "
                "Use this tool when the user asks about the current stock price, "
                "latest available price, today's price change, percentage change, "
                "intraday high, intraday low, opening price, or previous closing price. "
                "Returns the stock ticker, current price, absolute price change, "
                "percentage price change, day's high, day's low, opening price, "
                "previous close, and quote timestamp. "
                "The price change and percentage change are calculated relative "
                "to the previous closing price by the data provider. "
                "Outside regular trading hours, the latest available quote may "
                "represent the previous trading session. "
                "Do not assume the quote is a guaranteed real-time execution price. "
                "Do not use this tool for company financial ratios, company profiles, "
                "historical stock prices, or technical indicators. "
                "If the user provides a company name instead of a ticker, "
                "use the symbol lookup tool first. "
                "Do not fabricate missing quote information."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "symbol": {
                        "type": "string",
                        "description": (
                            "Stock ticker symbol of the company. "
                            "Examples: AAPL, MSFT, GOOGL, TSLA."
                        )
                    }
                },
                "required": ["symbol"],
                "additionalProperties": False
            }
        )



        return [symbol_lookup_tool,real_time_quote_tool,company_profile_tool,company_financials_tool]

    def get_stock_price_agent(self):
        print("Creating Stock Fundamentals Agent...")
        try:
            tools=self.get_stock_price_tools()
            agent=self.project_client.agents.create_version(
                agent_name=self.stock_price_agent_name,
                definition=PromptAgentDefinition(
                    model=self.model_deployment_name,
                    instructions=DeveloperInstructions().stock_price_agent_instruction,
                    tools=tools,
                )
            )
            print("Agent Created Sucessfully...")
            print(f"Agent_Name:{agent.name}; Agent_ID:{agent.id}; Agent_version:{agent.version}")

            return f"Agent_Name:{agent.name}; Agent_ID:{agent.id}; Agent_version:{agent.version}"
        except Exception as e:
            print(f"Failed to create stock_price_agent:{e}")
            raise

    def execute_stock_price_tool(self,tool_name: str, arguments: dict):
        tool_mapping = {
            "get_symbol_looakup": self.get_symbol_lookup,
            "get_company_profile" : self.get_company_profile,
            "get_company_basic_financials": self.get_company_basic_financials,
            "get_real_time_quote":self.get_real_time_quote,
            
        }
        tool_function = tool_mapping.get(tool_name)

        if tool_name is None:
            return {
                "error" : f"Unknown tool: {tool_name}"
            }
        try:
            result = tool_function(**arguments)
            print(f"Tool Result: {result}")

            return result
        except Exception as e:
            print(f"Tool Execution Error: {e}")

            return {
                "error": str(e),
                "tool_name": tool_name
            }

# StockPriceAssistant().get_stock_price_agent()