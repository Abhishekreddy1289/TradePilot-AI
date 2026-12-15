
import os
from loguru import logger

# Create logs directory
LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

# Remove default Loguru handler
logger.remove()

# Common filter
def log_filter(record):
    return (
        "conversation_id" in record["extra"]
        and "request_id" in record["extra"]
    )

# Console logging
logger.add(
    sink=lambda message: print(message, end=""),
    level="DEBUG",
    format=(
        "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
        "<level>{level: <8}</level> | "
        "conversation_id={extra[conversation_id]} | "
        "request_id={extra[request_id]} | "
        "<level>{message}</level>"
    ),
    filter=log_filter
)

# Daily file logging
logger.add(
    sink=os.path.join(LOG_DIR, "trade_assistant.log"),
    level="DEBUG",
    rotation="00:00",
    retention="30 days",
    encoding="utf-8",
    enqueue=True,
    format=(
        "{time:YYYY-MM-DD HH:mm:ss.SSS} | "
        "{level: <8} | "
        "conversation_id={extra[conversation_id]} | "
        "request_id={extra[request_id]} | "
        "{message}"
    ),
    filter=log_filter
)

# Export logger
def get_logger(conversation_id: str, request_id: str):

    return logger.bind(
        conversation_id=conversation_id,
        request_id=request_id
    )
