import os
import sys
import uuid
import json
import time
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel,Field
from langchain_agents.orchestration import TradeAssistant
from core.log import get_logger

trade_assistant=TradeAssistant()

app=FastAPI(
    title="Trade Assistant",
    version="1.0.0"
)

sys.path.append(
    os.path.dirname(os.path.abspath(__name__))
)



class ChatRequest(BaseModel):
    user_query:str = Field(
        ...,
        min_length=1,
        max_length=1000
    )
    conversation_id:str | None = Field(
        default=None,
        min_length=1,
        max_length=50
    )
    temperature:float = Field(
        default=0.2,
        ge=0,
        le=1
    )

@app.get("/")
def welcome():
    '''Welcome to Trade Assistant'''
    return {"message":"Welcome to Trade Assistant"}

@app.post("/trade-assistant")
def chat_assistant(request: ChatRequest):

    start_time= time.perf_counter()
    #Generate or reuse conversation ID
    conversation_id = request.conversation_id or str(uuid.uuid4())

    #Generate request ID
    request_id = str(uuid.uuid4())

    # Create request-specific logger
    log=get_logger(
        conversation_id=conversation_id,
        request_id=request_id
    )

    def event_stream():

        full_response = []

        try:
            # REQUEST STARTED
            log.info("REQUEST STARTED")
            log.info("USER QUERY: {}", request.user_query)

            #Send conversation ID immediately
            yield (
                f"event: conversation\n"
                f"data: {json.dumps({'conversation_id:':conversation_id})}\n\n"
            )

            #Stream generated tokens
            for token in trade_assistant.execute_trade_stream(
                query=request.user_query,
                thread_id=conversation_id
            ):
                full_response.append(token)

                yield (
                    f"event:token\n"
                    f"data:{json.dumps({'token':token})}\n\n"
                )
            #Send complete response
            final_response = "".join(full_response)

            yield (
                f"event: complete\n"
                f"data: {
                    json.dumps(
                        {
                            'conversation_id':conversation_id,
                            'final_response':final_response,
                            'status':'completed'
                        }
                    )
                }\n\n"
            )
            execution_time = round(
                time.perf_counter() - start_time, 3
            )

            # REQUEST COMPLETED
            log.info("FULL RESPONSE: {}", final_response)
            log.info("RESPONSE LENGTH: {} characters", len(final_response))
            log.info("EXECUTION TIME: {} seconds", execution_time)
            log.success("REQUEST COMPLETED")

        except Exception as e:
            log.exception("REQUEST FAILED")
            yield (
                f"event:error\n"
                f"data:{
                    json.dumps(
                        {
                            'conversation_id':conversation_id,
                            'message':str(e),
                            'status':'error'
                        }
                    )
                }\n\n"
            )
    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control":"no-cache",
            "Connection":"keep-alive",
            "X-Accel-Buffering":"no"
        }
    )