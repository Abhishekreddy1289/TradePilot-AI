Trade_Assistant/
│
├── main.py
├── .env
│
├── api/
│   ├── routes/
│   │   ├── auth.py
│   │   ├── chat.py
│   │   └── conversations.py
│   └── dependencies.py
│
├── core/
│   ├── config.py
│   ├── security.py
│   ├── logger.py
│   └── exceptions.py
│
├── database/
│   ├── connection.py
│   ├── models.py
│   └── repository.py
│
├── middleware/
│   ├── request_id.py
│   └── logging.py
│
├── langchain_agents/
│   ├── orchestration.py
│   ├── market_fundamentals.py
│   ├── market_news.py
│   └── stock_price.py
│
├── services/
│   ├── conversation_service.py
│   └── execution_service.py
│
├── logs/
│
├── data/
│   └── trade_assistant.db
│
└── tests/
    ├── test_auth.py
    ├── test_chat.py
    └── test_conversations.py