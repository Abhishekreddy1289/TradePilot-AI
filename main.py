import os
import sys
import uuid
import json
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel,Field
from langchain_agents.orchestration import TradeAssistant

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
    conversation_id:str = Field(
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

    # Generate conversation ID if not provided
    conversation_id = request.conversation_id or str(uuid.uuid4())

    def event_stream():

        try:

            # Send conversation ID to frontend
            yield f"data: {json.dumps({'conversation_id': conversation_id})}\n\n"

            # Stream agent response
            for token in trade_assistant.execute_trade_stream(
                query=request.user_query,
                thread_id=conversation_id
            ):

                yield f"data: {json.dumps({'token': token})}\n\n"

            # Signal completion
            yield f"data: {json.dumps({'status': 'completed'})}\n\n"

        except Exception as e:

            error_data = {
                "status": "error",
                "message": str(e)
            }

            yield f"data: {json.dumps(error_data)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )