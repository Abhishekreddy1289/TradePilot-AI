import os
import sys
import finnhub
import json
import re
from azure.identity import InteractiveBrowserCredential
from dotenv import load_dotenv
from datetime import datetime,timedelta
from dateutil.relativedelta import relativedelta
from langchain_core.messages import SystemMessage,HumanMessage
from langchain_azure_ai.chat_models import AzureAIOpenAIApiChatModel
from langchain_core.tools import tool,StructuredTool
from langchain.agents import create_agent

load_dotenv()

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from instructions import DeveloperInstructions

class NewsAssistant:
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
        self.news_agent=self.get_market_news_agent()

    def get_news_date_range(self,query:str) ->dict:
        return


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


    def get_company_news(self,symbol:str,from_date:str,to_date:str, limit:int = 10, offset:int = 0) -> dict:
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

            from_date (str): Start date for retrieving news articles.
                        Required format: "YYYY-MM-DD".
                        Example: "2026-12-01".

            to_date (str): End date for retrieving news articles.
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

        if not from_date.strip() or not from_date:
            raise ValueError("From date must required & format must 'YYYY-MM-DD'")
        if not to_date.strip() or not to_date:
            raise ValueError("To date must required & format must 'YYYY-MM-DD'")

        limit = max(1,min(limit,10))
        offset = max(0,offset)

        responses=self.finnhub_client.company_news(symbol=symbol.strip().upper(), _from=from_date, to=to_date)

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
        if (not category or category.strip().lower() not in ("general", "forex", "crypto", "merger")):
            raise ValueError(
                "Invalid category. Use general, forex, crypto or merger."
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

    
    def get_market_news_agent(self):
        try:
            print("Creating Stock News Agent....")
            tools= [
                StructuredTool.from_function(
                    func=self.get_news_date_range,
                    name="get_news_date_range",
                    description="""
                    Resolve natural-language time periods into exact start and end dates.

                    ALWAYS use this tool before retrieving company news.

                    The period argument supports arbitrary time expressions, including:

                    Relative days:
                    - today
                    - yesterday
                    - last 7 days
                    - last 15 days
                    - last 30 days
                    - last 90 days

                    Relative weeks:
                    - last week
                    - last 2 weeks
                    - last 8 weeks

                    Relative months:
                    - last month
                    - last 2 months
                    - last 3 months
                    - last 6 months
                    - last 12 months
                    - last 18 months

                    Relative years:
                    - last year
                    - last 2 years
                    - last 5 years

                    Calendar periods:
                    - this week
                    - this month
                    - this year
                    - January 2026
                    - March 2025

                    Explicit date ranges:
                    - 2026-01-01 to 2026-02-15
                    - 1 January 2026 to 15 February 2026

                    IMPORTANT:
                    - Preserve the exact time period requested by the user.
                    - Do not restrict the period to predefined values.
                    - Do not replace days with months or months with years.
                    - If no period is specified, use today.
                    - Return the calculated from_date and to_date.
                    - Never call company news without both dates.
                    """
                ),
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
                    func=self.get_company_news,
                    name="get_company_news",
                    description="""
                    Retrieve company-specific financial news.

                    Required parameters:
                    - symbol: Valid stock ticker.
                    - from_date: Start date in YYYY-MM-DD format.
                    - to_date: End date in YYYY-MM-DD format.

                    Before calling this tool:
                    1. Resolve the company ticker using get_symbol_lookup if needed.
                    2. Resolve the requested period using get_news_date_range.
                    3. Validate both dates.
                    4. Pass all required arguments.

                    Never call this tool with missing dates.
                    Supports pagination using limit and offset.
                    """
                ),
                StructuredTool.from_function(
                    func=self.get_market_news,
                    name="get_market_news",
                    description="""
                    Retrieve general financial market news based on the user's requested
                    market category.

                    WHEN TO USE THIS TOOL:

                    Use this tool when the user asks about:
                    - General stock market news.
                    - Overall financial market developments.
                    - Global economic news.
                    - Forex market updates.
                    - Cryptocurrency market news.
                    - Mergers and acquisitions.
                    - Recent market trends and developments.
                    - More market news articles.

                    CATEGORY SELECTION:

                    This tool supports exactly four categories:

                    1. general:
                    Use for:
                    - General stock market news.
                    - Financial market updates.
                    - Global economic developments.
                    - Stock market trends.
                    - Interest rates, inflation, and economic announcements.
                    - General business and financial news.

                    2. forex:
                    Use for:
                    - Foreign exchange market news.
                    - Currency market updates.
                    - USD, EUR, GBP, INR currency developments.
                    - Exchange rate-related market news.

                    3. crypto:
                    Use for:
                    - Cryptocurrency market news.
                    - Bitcoin and Ethereum developments.
                    - Crypto market trends.
                    - Blockchain and digital asset news.

                    4. merger:
                    Use for:
                    - Mergers and acquisitions.
                    - Company acquisition announcements.
                    - Business consolidation.
                    - Takeover-related news.
                    - Corporate merger developments.

                    CATEGORY RULES:

                    - Always select the most relevant category based on user intent.
                    - Never pass unsupported category values.
                    - Use "general" when the user asks for broad financial or market news.
                    - Do not use company news for general market news.
                    - Do not use this tool for company-specific news when
                    get_company_news is more appropriate.
                    - If the category is unclear, use "general".

                    ARGUMENT REQUIREMENTS:

                    category:
                        Required.
                        Must be one of:
                        "general", "forex", "crypto", "merger".

                    limit:
                        Number of articles to retrieve.
                        Default is 10.
                        Maximum allowed is 10.
                        Use the requested number when provided.

                    offset:
                        Starting index for pagination.
                        Default is 0.
                        Always start with offset=0 for a new request.

                    PAGINATION RULES:

                    The function returns:
                    - total_count
                    - returned_count
                    - paginated_news
                    - has_more
                    - next_offset

                    Follow these rules:
                    - Start with offset=0.
                    - Check has_more after retrieving articles.
                    - If the user requests more articles, call this tool again
                    using the same category.
                    - Use the returned next_offset as the next offset.
                    - Never reset offset to 0 when retrieving subsequent pages.
                    - Do not retrieve additional pages unnecessarily.
                    - Do not exceed the maximum limit of 10 articles per call.

                    RESPONSE HANDLING:

                    For each article, examine:
                    - headline
                    - summary
                    - source
                    - datetime
                    - url

                    Convert the Unix publication timestamp into a readable date.

                    Present:
                    - Article headline.
                    - Brief summary.
                    - Publisher/source.
                    - Publication date.
                    - Original article URL when available.

                    IMPORTANT:
                    - Summarize news objectively.
                    - Do not invent news articles or details.
                    - Do not present article headlines as independently verified facts.
                    - Clearly mention when no articles are returned.
                    - Preserve the requested category and pagination context.
                    """
                )
            ]

            agent=create_agent(
                model=self.llm,
                tools=tools,
                system_prompt=DeveloperInstructions().stock_news_agent_instruction
            )
            print("Agent Created Sucessfully...")

            return agent
        except Exception as e:
            print(f"Failed to create agent: {e}")
            raise

    def execute_news_agent(self,query: str):
        try:
            response=self.news_agent.invoke(
                {
                    "messages":[
                        {
                            "role": "user",
                            "content": query
                        }
                    ]
                }
            )
            print("="*20,"Full Response","="*20)
            print(f"Tool Result: {response}")
            print("="*57)

            return response["messages"][-1].content
        except Exception as e:
            return {
                "error": str(e)
            }

news_agent=NewsAssistant()

while True:
    user_query = input("Enter you query: ")

    if user_query.lower() in ("exit","quit","bye"):
        print("Goodbye")
        break

    response= news_agent.execute_news_agent(user_query)
    print("="*20,"Agent Response","="*20)
    print(f"Agent Response: {response}")
    print("="*57)