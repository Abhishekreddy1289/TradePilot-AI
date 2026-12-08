import os
import sys
import finnhub
from azure.identity import InteractiveBrowserCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import PromptAgentDefinition,FunctionTool
from dotenv import load_dotenv
from datetime import datetime,timedelta
from dateutil.relativedelta import relativedelta

load_dotenv()

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from instructions import DeveloperInstructions

class StockNewsAssistant:
    def __init__(self):
        self.stock_news_agent_name="stock-news-assistant"
        self.project_endpoint=os.getenv("PROJECT_ENDPOINT")
        self.model_deployment_name=os.getenv("MODEL_DEPLOYMENT_NAME")
        self.finnhub_client=finnhub.Client(api_key=os.getenv("FINNHUB_API_KEY"))
        self.project_client= AIProjectClient(
            endpoint=self.project_endpoint,
            credential=InteractiveBrowserCredential()
        )

    def get_news_date_range(self,period:str) ->dict:
        """
        Calculate the start and end dates for retrieving financial or company
        news based on the time period requested by the user.

        Use this function when the user asks:
        - Show me the latest news.
        - Show today's news.
        - Get yesterday's news.
        - Show news from the last 7 days or 1 week.
        - Show news from the last 1 month.
        - Show news from the last 3 months.
        - Show news from the last 6 months.
        - Show news from the last 1 year.
        - Get news from a specific relative time period.

        Args:
            period (str): Time period requested by the user.

                        Supported examples:
                        - "today"
                        - "latest"
                        - "yesterday"
                        - "last 1 week"
                        - "last 7 days"
                        - "last 1 month"
                        - "last 3 months"
                        - "last 6 months"
                        - "last 1 year"

        Returns:
            dict: Date range containing:
                - _from (str): Start date in YYYY-MM-DD format.
                - _to (str): End date in YYYY-MM-DD format.

        Date Range Examples:
            If today's date is 2026-12-08:

            1. Latest news / Today's news:
            {
                "_from": "2026-12-08",
                "_to": "2026-12-08"
            }

            2. Yesterday's news:
            {
                "_from": "2026-12-07",
                "_to": "2026-12-07"
            }

            3. Last 1 week:
            {
                "_from": "2026-12-01",
                "_to": "2026-12-08"
            }

            4. Last 1 month:
            {
                "_from": "2026-11-08",
                "_to": "2026-12-08"
            }

            5. Last 3 months:
            {
                "_from": "2026-09-08",
                "_to": "2026-12-08"
            }

        Agent Instructions:
            - Use this function to calculate dates dynamically based on the
            time period mentioned by the user.
            - Always use the current date from the datetime library.
            - Never hardcode today's date or calculate dates manually.
            - For latest news, today, or today's news, use today's date
            for both _from and _to.
            - For yesterday's news, use yesterday's date for both dates.
            - For relative periods, calculate the start date by subtracting
            the requested duration from today's date.
            - Always use today's date as the _to date for past-period queries.
            - Return dates strictly in YYYY-MM-DD format.
            - Do not confuse one week with one month or one month with 30 days.
            - Use calendar-based month and year calculations.
            - Pass the returned _from and _to values directly to the
            company news or market news function.
        """
        today = datetime.now().date()
        period = period.strip().lower()

        if period in ("today", "latest", "today's news", "latest news"):
            start_date = today
        elif period in ("yesterday", "yesterday's news"):
            start_date = today - timedelta(days=1)
            today = start_date
        elif period in ("last 1 week", "last week", "last 7 days", "last week news"):
            start_date = today - timedelta(days=7)

        elif period in ("last 1 month", "last month", "last month news"):
            start_date = today - relativedelta(months=1)

        elif period in ("last 3 months", "last 3 month"):
            start_date = today - relativedelta(months=3)

        elif period in ("last 6 months", "last 6 month"):
            start_date = today - relativedelta(months=6)

        elif period in ("last 1 year", "last year", "last 12 months"):
            start_date = today - relativedelta(years=1)

        else:
            raise ValueError(
                "Unsupported period. Use today, yesterday, last 1 week, "
                "last 1 month, last 3 months, last 6 months, or last 1 year."
            )
        return {
                    "_from": start_date.strftime("%Y-%m-%d"),
                    "_to": today.strftime("%Y-%m-%d")
                }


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

    def get_company_news(self,symbol:str,_from:str,_to:str, limit:int = 10, offset:int = 0) -> dict:
        """
        Retrieve company-related news articles for a specified stock ticker symbol
        within a given date range. This function supports pagination, allowing
        news articles to be retrieved in multiple pages instead of returning
        all available articles in a single request.

        Use this function when the user asks:
        - What is the latest news about a company or stock?
        - Show recent news articles for a particular stock.
        - What are the company announcements or business updates?
        - Show news published between two specific dates.
        - Get more news articles for a company.
        - Summarize recent news and developments about a company.

        Args:
            symbol (str): Stock ticker symbol of the company.
                        Examples: "AAPL", "MSFT", "TSLA", "GOOGL".

            _from (str): Start date for retrieving news articles.
                        Required format: "YYYY-MM-DD".
                        Example: "2026-12-01".

            _to (str): End date for retrieving news articles.
                    Required format: "YYYY-MM-DD".
                    Example: "2026-12-08".

            limit (int, optional): Number of news articles to retrieve per page.
                                Defaults to 10. Minimum value is 1 and
                                maximum value is 10.

            offset (int, optional): Starting index of the news articles to retrieve.
                                    Defaults to 0.
                                    Use 0 to retrieve the first page.
                                    Use the returned next_offset value to retrieve
                                    the next page of articles.

        Returns:
            dict: Paginated company news information containing:

                - total_count (int): Total number of news articles available
                                    for the specified stock and date range.

                - returned_count (int): Number of articles returned in the
                                        current page.

                - paginated_news (list): News articles returned for the
                                        current page. Each article contains:
                    - category (str): News category.
                    - datetime (int): Publication timestamp in Unix format.
                    - headline (str): News article headline.
                    - id (int): Unique article identifier.
                    - image (str): Article image URL, if available.
                    - related (str): Associated stock ticker symbol.
                    - source (str): News publisher or source.
                    - summary (str): Article summary or description.
                    - url (str): Original article URL.

                - has_more (bool): Indicates whether more news articles are
                                available after the current page.

                - next_offset (int | None): Starting index for retrieving the
                                            next page. If no more articles are
                                            available, returns None.

        Pagination Example:
            Suppose 25 news articles are available and the limit is 10.

            First request:
                limit = 10
                offset = 0

                Returns articles 1-10.
                has_more = True
                next_offset = 10

            Second request:
                limit = 10
                offset = 10

                Returns articles 11-20.
                has_more = True
                next_offset = 20

            Third request:
                limit = 10
                offset = 20

                Returns articles 21-25.
                has_more = False
                next_offset = None

        Agent Instructions:
            - Start with offset=0 when retrieving company news.
            - Use limit to control how many articles are returned per request.
            - Do not assume that total_count represents the number of articles
            returned in the current page.
            - Check has_more to determine whether additional pages are available.
            - When the user requests more articles, call the function again
            using the same symbol and date range, with offset set to next_offset.
            - Do not reset offset to 0 when retrieving subsequent pages.
            - Do not call additional pages unnecessarily. Retrieve more pages
            only when requested or needed to fulfill the user's query.
            - Use total_count, returned_count, and has_more to explain the
            pagination status when relevant.
            - Use the article headline, summary, source, and publication date
            to understand and present the news.
            - Convert the Unix timestamp into a readable publication date.
            - Include the original article URL when available.
            - Verify that the headline and summary are relevant to the requested
            company before presenting an article.
        """
        if not symbol.strip() or not symbol:
            raise ValueError("Stock ticker symbol will required")

        if not _from.strip() or not _from:
            raise ValueError("From date must required & format must 'YYYY-MM-DD'")
        if not _to.strip() or not _to:
            raise ValueError("To date must required & format must 'YYYY-MM-DD'")

        limit = max(1,min(limit,10))
        offset = max(0,offset)

        responses=self.finnhub_client.company_news(symbol=symbol.strip().upper(), _from=_from, to=_to)

        #total news
        total_count= len(responses)

        #Apply pagination
        paginated_news=responses[offset:offset+limit]
        next_offset=offset + len(paginated_news)

        return {
            "total_count" : total_count,
            "returned_count" : len(paginated_news),
            "paginated_news" : paginated_news,
            "has_more" : next_offset < total_count,
            "next_offset" : next_offset if next_offset < total_count else None
        }

    def get_market_news(self,category:str, limit:int = 10, offset:int = 0) -> dict:
        """
        Retrieve general financial and market-related news articles for a
        specified news category. This function supports pagination, allowing
        news articles to be retrieved in multiple pages instead of returning
        all available articles in a single request.

        Use this function when the user asks:
        - What is the latest stock market news?
        - Show me general financial market news.
        - What are the latest Forex market updates?
        - Show recent cryptocurrency news.
        - What are the latest merger and acquisition news?
        - Give me recent financial or economic news.
        - Show more market news articles.
        - Summarize the latest market developments.

        Args:
            category (str): Category of market news to retrieve.
                            Supported categories:
                            - "general": General financial and market news.
                            - "forex": Foreign exchange market news.
                            - "crypto": Cryptocurrency market news.
                            - "merger": Mergers and acquisitions news.

            limit (int, optional): Number of news articles to retrieve per page.
                                Defaults to 10. Minimum value is 1 and
                                maximum value is 10.

            offset (int, optional): Starting index of news articles to retrieve.
                                    Defaults to 0.
                                    Use 0 to retrieve the first page.
                                    Use the returned next_offset value to
                                    retrieve the next page.

        Returns:
            dict: Paginated market news information containing:

                - total_count (int): Total number of news articles available
                                    for the specified category.

                - returned_count (int): Number of news articles returned
                                        in the current page.

                - paginated_news (list): List of news articles returned
                                        for the current page. Each article
                                        may contain:
                    - category (str): News category.
                    - datetime (int): Publication timestamp in Unix format.
                    - headline (str): News article headline.
                    - id (int): Unique article identifier.
                    - image (str): Article image URL, if available.
                    - related (str): Related stock ticker symbol, if available.
                    - source (str): News publisher or source.
                    - summary (str): News article summary or description.
                    - url (str): Original article URL.

                - has_more (bool): Indicates whether additional news articles
                                are available after the current page.

                - next_offset (int | None): Starting index for retrieving
                                            the next page of articles.
                                            Returns None when no additional
                                            articles are available.

        Pagination Example:
            Suppose 25 market news articles are available and the limit is 10.

            First request:
                category = "general"
                limit = 10
                offset = 0

                Returns articles 1-10.
                has_more = True
                next_offset = 10

            Second request:
                category = "general"
                limit = 10
                offset = 10

                Returns articles 11-20.
                has_more = True
                next_offset = 20

            Third request:
                category = "general"
                limit = 10
                offset = 20

                Returns articles 21-25.
                has_more = False
                next_offset = None

        Agent Instructions:
            - Use this function to retrieve general market news based on
            the user's requested news category.
            - Always use one of the supported categories:
            "general", "forex", "crypto", or "merger".
            - Use "general" when the user asks for general stock market,
            financial market, or economic news.
            - Use "forex" for foreign exchange-related news.
            - Use "crypto" for cryptocurrency-related news.
            - Use "merger" for mergers and acquisitions-related news.
            - Start with offset=0 when retrieving market news.
            - Use limit to control the number of articles returned per page.
            - Check has_more to determine whether additional pages are available.
            - When additional articles are requested, call the function again
            using the same category and set offset to the returned next_offset.
            - Do not reset offset to 0 when retrieving subsequent pages.
            - Do not retrieve additional pages unnecessarily. Fetch more pages
            only when requested or required to answer the user's query.
            - Use total_count, returned_count, has_more, and next_offset to
            track pagination correctly.
            - Present news using the headline, summary, source, and publication
            date.
            - Convert the Unix publication timestamp into a human-readable date.
            - Include the original article URL when available.
            - Summarize news objectively and avoid presenting article headlines
            as independently verified facts.
        """
        if not category.strip() or not category or category.strip().lower() in ("general","forex","crypto","merger"):
            raise ValueError(
                            "Invalid category. Category is required and must be one of: "
                            "'general', 'forex', 'crypto', or 'merger'."
                        )
        limit = max(1,min(limit,10))
        offset = max(0,offset)
        responses=self.finnhub_client.general_news(category=category.strip().lower())

        total_count=len(responses)

        #Apply Pagination
        paginated_news=responses[offset:offset+limit]
        next_offset= offset + len(paginated_news)

        return {
            "total_count" : total_count,
            "returned_count" : len(paginated_news),
            "paginated_news" : paginated_news,
            "has_more" : next_offset < total_count,
            "next_offset" : next_offset if next_offset < total_count else None
        }

    def get_stock_news_tools(self):
        news_date_range_tool = FunctionTool(
            name="get_news_date_range",
            description=(
                "Calculate the start and end dates for retrieving company or market news "
                "based on the time period requested by the user. "
                "Use this tool when the user asks for latest news, today's news, yesterday's news, "
                "last week's news, last month's news, or news from the last 3 months, 6 months, "
                "or 1 year. "
                "The tool dynamically calculates dates using the current system date and returns "
                "the date range in YYYY-MM-DD format. "
                "For latest news or today's news, both _from and _to must be today's date. "
                "For yesterday's news, both dates must be yesterday's date. "
                "For relative periods, calculate _from by subtracting the requested duration "
                "from today's date and use today's date as _to. "
                "Use calendar-based calculations for months and years. "
                "Pass the returned _from and _to values directly to get_company_news. "
                "This tool only calculates dates; it does not retrieve news articles."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "period": {
                        "type": "string",
                        "description": (
                            "Time period requested by the user. "
                            "Supported values: today, latest, today's news, latest news, "
                            "yesterday, yesterday's news, last 1 week, last week, "
                            "last 7 days, last week news, last 1 month, last month, "
                            "last month news, last 3 months, last 3 month, "
                            "last 6 months, last 6 month, last 1 year, "
                            "last year, last 12 months."
                        )
                    }
                },
                "required": ["period"],
                "additionalProperties": False
            }
        )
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
                "If the correct exchange listing is unclear, ask the user for clarification. "
                "Use the selected ticker symbol for subsequent stock quote, fundamentals, "
                "company news, and historical market data requests. "
                "Supports pagination with a maximum of 5 results per call. "
                "If the required symbol is not found in the current results and has_more "
                "is true, retrieve the next page using next_offset."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": (
                            "Company name, stock name, or search keyword. "
                            "Examples: Apple, Microsoft, Tesla, Reliance Industries."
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
                            "Use 0 for the first page. Use the next_offset value "
                            "from the previous response to retrieve the next page. "
                            "Default: 0."
                        ),
                        "default": 0,
                        "minimum": 0
                    }
                },
                "required": ["name"],
                "additionalProperties": False
            }
        )
        company_news_tool = FunctionTool(
            name="get_company_news",
            description=(
                "Retrieve company-related news articles for a specified stock ticker symbol "
                "within a given date range. "
                "Use this tool when the user asks for company-specific news, latest company "
                "updates, business announcements, financial developments, or media coverage. "
                "Requires a valid stock ticker symbol, start date (_from), and end date (_to) "
                "in YYYY-MM-DD format. "
                "If the user provides a company name instead of a ticker symbol, first call "
                "get_symbol_lookup to identify the correct stock ticker. "
                "If the user specifies a relative time period such as latest, today, yesterday, "
                "last week, or last month, first call get_news_date_range to calculate "
                "the appropriate date range. "
                "Returns paginated news articles containing headline, summary, publication "
                "timestamp, source, related stock symbol, article URL, and image URL when available. "
                "The response includes total_count, returned_count, paginated_news, has_more, "
                "and next_offset. "
                "Supports pagination with a maximum of 10 articles per request. "
                "Always start with offset=0 for the first page. "
                "When additional articles are requested and has_more is true, call this tool "
                "again using the same stock symbol and date range with offset set to next_offset. "
                "Do not retrieve additional pages unnecessarily. "
                "Verify article relevance using the headline and summary before presenting news. "
                "Provide original article URLs when available."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "symbol": {
                        "type": "string",
                        "description": (
                            "Stock ticker symbol of the company. "
                            "Examples: AAPL, MSFT, TSLA, GOOGL, RELIANCE."
                        )
                    },
                    "_from": {
                        "type": "string",
                        "description": (
                            "Start date for retrieving company news. "
                            "Required format: YYYY-MM-DD. "
                            "Example: 2026-12-01."
                        )
                    },
                    "_to": {
                        "type": "string",
                        "description": (
                            "End date for retrieving company news. "
                            "Required format: YYYY-MM-DD. "
                            "Example: 2026-12-08."
                        )
                    },
                    "limit": {
                        "type": "integer",
                        "description": (
                            "Maximum number of news articles to return per request. "
                            "Minimum: 1, Maximum: 10. Default: 10."
                        ),
                        "default": 10,
                        "minimum": 1,
                        "maximum": 10
                    },
                    "offset": {
                        "type": "integer",
                        "description": (
                            "Starting position for retrieving news articles. "
                            "Use 0 for the first page. Use next_offset from the previous "
                            "response to retrieve the next page. Default: 0."
                        ),
                        "default": 0,
                        "minimum": 0
                    }
                },
                "required": ["symbol", "_from", "_to"],
                "additionalProperties": False
            }
        )
        market_news_tool = FunctionTool(
            name="get_market_news",
            description=(
                "Retrieve general financial and market-related news articles based on a "
                "specified news category. Use this tool when the user asks for general "
                "stock market news, financial market updates, Forex news, cryptocurrency "
                "news, or merger and acquisition news. "
                "Supported categories are general, forex, crypto, and merger. "
                "Use general for overall financial market and economic news, forex for "
                "foreign exchange news, crypto for cryptocurrency news, and merger for "
                "mergers and acquisitions news. "
                "This tool retrieves market news by category and does not require a stock "
                "ticker symbol or date range. "
                "Returns paginated news articles containing headline, summary, publication "
                "timestamp, source, related stock symbol, article URL, and image URL "
                "when available. "
                "The response includes total_count, returned_count, paginated_news, "
                "has_more, and next_offset. "
                "Supports pagination with a maximum of 10 articles per request. "
                "Always start with offset=0 for the first page. "
                "When additional articles are requested and has_more is true, call this "
                "tool again using the same category with offset set to next_offset. "
                "Do not retrieve additional pages unnecessarily. "
                "Present relevant news using the headline, summary, source, and publication "
                "date. Include original article URLs when available."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "category": {
                        "type": "string",
                        "description": (
                            "Category of market news to retrieve. "
                            "Allowed values: general, forex, crypto, merger. "
                            "Use general for overall financial market news, forex for "
                            "foreign exchange news, crypto for cryptocurrency news, "
                            "and merger for mergers and acquisitions news."
                        ),
                        "enum": ["general", "forex", "crypto", "merger"]
                    },
                    "limit": {
                        "type": "integer",
                        "description": (
                            "Maximum number of news articles to return per request. "
                            "Minimum: 1, Maximum: 10. Default: 10."
                        ),
                        "default": 10,
                        "minimum": 1,
                        "maximum": 10
                    },
                    "offset": {
                        "type": "integer",
                        "description": (
                            "Starting position for retrieving news articles. "
                            "Use 0 for the first page. Use next_offset from the previous "
                            "response to retrieve the next page. Default: 0."
                        ),
                        "default": 0,
                        "minimum": 0
                    }
                },
                "required": ["category"],
                "additionalProperties": False
            }
        )
        return [
                    news_date_range_tool,
                    symbol_lookup_tool,
                    company_news_tool,
                    market_news_tool
                ]
    def get_stock_news_agent(self):
        try:
            print("Creating Stock News Agent....")
            tools= self.get_stock_news_tools()

            agent=self.project_client.agents.create_version(
                agent_name=self.stock_news_agent_name,
                definition=PromptAgentDefinition(
                    model=self.model_deployment_name,
                    instructions=DeveloperInstructions().stock_news_agent_instruction,
                    tools=tools
                )
            )
            print("Agent Created Sucessfully...")
            print(f"Agent_Name:{agent.name}; Agent_ID:{agent.id}; Agent_version:{agent.version}")

            return f"Agent_Name:{agent.name}; Agent_ID:{agent.id}; Agent_version:{agent.version}"
        except Exception as e:
            print(f"Failed to create agent: {e}")
            raise

    def execute_stock_news_tool(self,tool_name: str, arguments: dict):
        tool_mapping = {
            "get_symbol_lookup": self.get_symbol_lookup,
            "get_company_news": self.get_company_news,
            "get_market_news": self.get_market_news,
            "get_news_date_range":self.get_news_date_range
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

# StockNewsAssistant().get_stock_news_agent()