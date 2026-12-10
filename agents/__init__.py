import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.stock_fundamentals import StockFundamentalsAssistant
from agents.stock_news import StockNewsAssistant
from agents.stock_price import StockPriceAssistant
from agents.trade_supervisor_agent import TradingAssistant
from services import a2a_connection

import time

def main():
    StockPriceAssistant().get_stock_price_agent()
    time.sleep(5)
    StockNewsAssistant().get_stock_news_agent()
    time.sleep(5)
    StockFundamentalsAssistant().get_stock_fundamentals_agent()
    time.sleep(5)
    a2a_connection.main()
    time.sleep(5)
    TradingAssistant().create_trading_agent()


if __name__ == "main":
    main()
