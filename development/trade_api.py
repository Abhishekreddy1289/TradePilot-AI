import finnhub
import os
from dotenv import load_dotenv

load_dotenv()

finnhub_client=finnhub.Client(api_key=os.getenv("FINNHUB_API_KEY"))


#Symbol Lookup
# symbol_=finnhub_client.symbol_lookup("Pineapple")
# print(symbol_["result"][0]["description"])
# print(symbol_["result"][0]["displaySymbol"])

#Stock Symbol
# limit=20
# offset=2
# limit=max(1,min(limit,100))
# offset=max(0,offset)

# stocks = finnhub_client.stock_symbols(exchange="US")
# total_count=len(stocks)

# #Apply pagination
# paginated_stocks = stocks[offset:offset+limit]
# next_offset = offset + len(paginated_stocks)

# print(f"Total_count:{total_count}\nreturned_count:{len(paginated_stocks)}\nStocks:{paginated_stocks}\nhas_more:{next_offset < total_count}\nnext_offset:{next_offset if next_offset < total_count else None}")


#Market Status
# stock_=finnhub_client.market_status(exchange="US")
# print(stock_) #{'exchange': 'US', 'holiday': None, 'isOpen': False, 'session': 'overnight', 't': 1796623291, 'timezone': 'America/New_York'}

#Market Holiday
# stock_=finnhub_client.market_holiday(exchange="US")
# print(stock_)

#Company Profile
# stock_=finnhub_client.company_profile2(symbol="AAPL")
# print(stock_)

#Company News
# news=finnhub_client.company_news("AAPL",_from="2026-12-01",to="2026-12-31")
# print(news)

#Market News
# news=finnhub_client.general_news(category="general")
# print(news)

#Basic Financials
# stock_=finnhub_client.company_basic_financials("AAPL",metric="all")
# print(stock_["metric"])

#Insider transactions
# transactions=finnhub_client.stock_insider_transactions(symbol="AAPL",_from="2026-11-20",to="2026-12-31")
# print(transactions)

#Insider Sentiment
# sentiment=finnhub_client.stock_insider_sentiment(symbol="AAPL",_from="2026-11-20",to="2026-12-31")
# print(sentiment)

#Earnings Surprises
# earnings=finnhub_client.company_earnings(symbol="AAPL",limit=5)
# print(earnings)

#Earnings Calender
# earnings=finnhub_client.earnings_calendar(symbol="MSFT",_from="2026-01-01",to="2026-12-31",international=False)
# print(earnings)

#Real Time Quote Data
# quote=finnhub_client.quote(symbol="AAPL")
# print(quote)