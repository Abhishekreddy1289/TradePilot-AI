import os
import sys
import finnhub
from azure.identity import InteractiveBrowserCredential
from dotenv import load_dotenv
from datetime import datetime,timedelta
from dateutil.relativedelta import relativedelta
from langchain_core.messages import SystemMessage,HumanMessage
from langchain_azure_ai.chat_models import AzureAIOpenAIApiChatModel
from langchain_core.tools import tool,StructuredTool
from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver
from langchain_core.messages import AIMessageChunk,AIMessage,ToolMessage

load_dotenv()

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from instructions import DeveloperInstructions
from services.middlewares import create_news_context_middleware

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

    def get_news_date_range(self, type:str = "days", number:int = 0) ->dict:
        """
        Calculates the news date range based on the specified time period (days, months, or years).

        Args:
            type (str): Time period type - "days", "weeks", "months", or "years".
            number (int): Number of days, months, or years to look back.

        Returns:
            dict: Dictionary containing:
                from_date (str): Start date in YYYY-MM-DD format.
                to_date (str): End date in YYYY-MM-DD format.

        Raises:
            ValueError: If the time period type is unsupported or the number is invalid.
        """
        try:
            today=datetime.now().date()
            if type.lower() == "days" and number >= 0:
                if int(number) == 0:
                    start_date = today
                else:
                    start_date = today - timedelta(days=number)
            elif type.lower() == "months" and number >=1 :
                if number == 0:
                    number = 1
                start_date = today - relativedelta(months=number)
            elif type.lower() == "weeks" and number >=1 :
                if number == 0:
                    number = 1
                start_date = today - relativedelta(weeks=number)
            elif type.lower() == "years" and number >= 1:
                if number == 0:
                    number = 1
                start_date = today - relativedelta(years=number)
            else:
                raise ValueError(
                    "Unsupported type. Use days, weeks, months or years."
                    "number must postive integer or zero for days."
                )
            return {
                "from_date":start_date.strftime("%Y-%m-%d"),
                "to_date": today.strftime("%Y-%m-%d")
            }
        except Exception as e:
            status_code = getattr(e, "status_code", None)

            print("\n========== FINNHUB TOOL ERROR ==========")
            print("Tool: get_news_date_range")
            print("Error:", repr(e))
            print("Status Code:", status_code)
            print("========================================\n")

            # Return a normal tool result instead of raising an exception.
            return {
                "status": "error",
                "tool": "get_news_date_range",
                "error_type": type(e).__name__,
                "status_code": status_code,
                "retryable": status_code == 429 or (
                    isinstance(status_code, int) and status_code >= 500
                ),
                "message": (
                    "Finnhub rejected the date request. "
                    "Check API subscription and endpoint permissions."
                    if status_code == 403
                    else "Unable to retrieve date range."
                )
            }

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
                        "Finnhub rejected the Symbol Lookup request. "
                        "Check API subscription and endpoint permissions."
                        if status_code == 403
                        else "Unable to retrieve symbol."
                    )
                }


    def get_company_news(self,symbol:str,from_date:str,to_date:str, limit:int = 10, offset:int = 0) -> dict:
        """
        Retrieves company-specific news for a stock ticker within a specified date range, with pagination support.

        Args:
            symbol (str): Company stock ticker (e.g., AAPL, MSFT, TSLA).
            from_date (str): Start date in YYYY-MM-DD format.
            to_date (str): End date in YYYY-MM-DD format.
            limit (int): Number of articles per page (default 10, maximum 10).
            offset (int): Starting index for pagination (default 0).

        Returns:
            dict: Paginated company news containing total_count, returned_count,
                paginated_news, has_more, and next_offset.

        Agent Instructions:
            - Use this tool for company-specific news, announcements, and business updates.
            - Extract the correct stock ticker from the user's query.
            - Use the requested date range.
            - Start with offset=0 for new requests.
            - Use next_offset for subsequent pages when more articles are requested.
            - Keep the same symbol and date range during pagination.
            - Avoid unnecessary pagination.
            - Convert Unix timestamps into readable publication dates.
            - Present relevant headlines, summaries, sources, publication dates,
            and original URLs when available.
            - Verify article relevance to the requested company.
            - Summarize news objectively without inventing details.
        """
        try:
        
            if not symbol.strip() or not symbol:
                raise ValueError("Stock ticker symbol will required")

            if not from_date or not to_date:
                raise ValueError("Both from_date and to_date are required.")

            datetime.strptime(from_date, "%Y-%m-%d")
            datetime.strptime(to_date, "%Y-%m-%d")

            if from_date > to_date:
                raise ValueError("from_date cannot be after to_date")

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
        except Exception as e:
            status_code = getattr(e, "status_code", None)

            print("\n========== FINNHUB TOOL ERROR ==========")
            print("Tool: get_company_news")
            print("Error:", repr(e))
            print("Status Code:", status_code)
            print("========================================\n")

            # Return a normal tool result instead of raising an exception.
            return {
                "status": "error",
                "tool": "get_company_news",
                "error_type": type(e).__name__,
                "status_code": status_code,
                "retryable": status_code == 429 or (
                    isinstance(status_code, int) and status_code >= 500
                ),
                "message": (
                    "Finnhub rejected the news request. "
                    "Check API subscription and endpoint permissions."
                    if status_code == 403
                    else "Unable to retrieve company news."
                )
            }

    
    def get_market_news(self,category:str, limit:int = 10, offset:int = 0) -> dict:
        """
        Retrieves financial and market news by category with pagination support.

        Supported categories:
        - general: Stock market, financial and economic news.
        - forex: Foreign exchange and currency market news.
        - crypto: Cryptocurrency and digital asset news.
        - merger: Mergers and acquisitions news.

        Args:
            category (str): News category (general, forex, crypto, merger).
            limit (int): Number of articles per page (default 10, maximum 10).
            offset (int): Starting index for pagination (default 0).

        Returns:
            dict: Paginated news results containing total_count, returned_count,
                paginated_news, has_more, and next_offset.

        Agent Instructions:
            - Select the category based on user intent.
            - Start with offset=0 for new requests.
            - Use next_offset to retrieve subsequent pages when requested.
            - Do not fetch additional pages unnecessarily.
            - Present headline, summary, source, readable publication date,
            and original URL when available.
            - Summarize news objectively without inventing details.
        """
        try:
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
        except Exception as e:
            status_code = getattr(e, "status_code", None)

            print("\n========== FINNHUB TOOL ERROR ==========")
            print("Tool: get_market_news")
            print("Error:", repr(e))
            print("Status Code:", status_code)
            print("========================================\n")

            # Return a normal tool result instead of raising an exception.
            return {
                "status": "error",
                "tool": "get_market_news",
                "error_type": type(e).__name__,
                "status_code": status_code,
                "retryable": status_code == 429 or (
                    isinstance(status_code, int) and status_code >= 500
                ),
                "message": (
                    "Finnhub rejected the market news request. "
                    "Check API subscription and endpoint permissions."
                    if status_code == 403
                    else "Unable to retrieve market news."
                )
            }

    
    def get_market_news_agent(self):
        try:
            print("Creating Stock News Agent....")
            tools= [
                StructuredTool.from_function(
                    func=self.get_news_date_range,
                    name="get_news_date_range",
                    description = """
                    Calculates the news search date range based on a user's requested time period. Extract two parameters from the query: type and number.

                    Supported types:
                    - days: Use 0 or any positive integer. 0 means today's news, 1 means yesterday's news, and 4 means news from 4 days ago.
                    - weeks: Use a positive integer representing the number of weeks to look back.
                    - months: Use a positive integer representing the number of months to look back.
                    - years: Use a positive integer representing the number of years to look back.

                    Examples:
                    - "Latest news" or "today's news" -> type="days", number=0.
                    - "Yesterday's Apple news" -> type="days", number=1.
                    - "Apple news from 4 days ago" -> type="days", number=4.
                    - "News from 2 weeks ago" -> type="weeks", number=2.
                    - "Apple news from last 3 months" -> type="months", number=3.
                    - "Microsoft news from last 2 years" -> type="years", number=2.

                    Always extract the appropriate type and number from the user's query. Use only days, weeks, months, or years.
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
                    description = """
                    Retrieves general financial and market news based on the user's intent.

                    Use for stock market updates, global economic developments, forex and currency news, cryptocurrency trends, mergers and acquisitions, and general financial market updates. Do not use for company-specific news; use get_company_news instead.

                    Supported categories (exactly four):
                    - general: Stock markets, global economy, inflation, interest rates, business and financial developments. Default for broad market queries.
                    - forex: Foreign exchange, USD, EUR, GBP, INR and currency market updates.
                    - crypto: Bitcoin, Ethereum, blockchain and digital asset news.
                    - merger: Mergers, acquisitions, takeovers and corporate consolidation.

                    Arguments:
                    - category (str): Required. Select the most relevant supported category.
                    - limit (int): Number of articles, default 10, maximum 10.
                    - offset (int): Pagination starting index, default 0.

                    Pagination: Always start with offset=0 for new requests. Check has_more and use next_offset for subsequent requests when more articles are requested. Never reset offset during pagination or retrieve unnecessary pages.

                    Returns article headlines, summaries, sources, publication timestamps and URLs, along with pagination metadata. Convert timestamps into readable dates and present objective summaries with original URLs when available. Never invent article details.
                    """
                )
            ]

            #Conversation persistence
            checkpointer = InMemorySaver()

            #Conversation context management
            context_middleware = create_news_context_middleware(max_tokens=4000)

            agent=create_agent(
                model=self.llm,
                tools=tools,
                system_prompt=DeveloperInstructions().stock_news_agent_instruction,
                checkpointer=checkpointer,
                middleware=[
                    context_middleware
                ]
            )
            print("Agent Created Sucessfully...")

            return agent
        except Exception as e:
            print(f"Failed to create agent: {e}")
            raise

    def execute_news_agent(self,query: str, thread_id: str):
        try:
            response=self.news_agent.invoke(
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

    def execute_news_agent_stream(self, query:str, thread_id:str):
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

            for chunk in self.news_agent.stream(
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


news_agent=NewsAssistant()
import uuid

thread_id= uuid.uuid4()

while True:
    user_query = input("Enter you query: ")

    if user_query.lower() in ("exit","quit","bye"):
        print("Goodbye")
        break

    # response= news_agent.execute_news_agent(query=user_query,thread_id=thread_id)
    response= news_agent.execute_news_agent_stream(query=user_query,thread_id=thread_id)
    print("="*20,"Agent Response","="*20)
    print(f"Agent Response: {response}")
    print("="*57)