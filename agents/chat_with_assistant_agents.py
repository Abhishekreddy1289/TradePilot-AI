from azure.ai.projects import AIProjectClient
from azure.identity import InteractiveBrowserCredential
from dotenv import load_dotenv
import os

load_dotenv()

class AssistantAgents:
    def __init__(self):
        self.stock_fundamentals_agent_name="stock-fundamentals-assistant"
        self.stock_price_agent_name="stock-price-assistant"
        self.stock_news_agent_name="stock-news-assistant"

        self.project_endpoint=os.getenv("PROJECT_ENDPOINT")
        self.model_deployment_name=os.getenv("MODEL_DEPLOYMENT_NAME")

        self.project_client=AIProjectClient(
            endpoint=self.project_endpoint,
            credential=InteractiveBrowserCredential()
        )
        self.openai_client= self.project_client.get_openai_client()


    def chat_with_stock_fundamentals_agent(self,query:str,conversation_id:str | None = None):
        print("Chat Stock Fundamentals Agent...")
        try:
            if not conversation_id:
                conversation=self.openai_client.conversations.create()
                conversation_id=conversation.id
            response=self.openai_client.responses.create(
                input=query,
                conversation=conversation_id,
                extra_body={
                    "agent_reference" : {
                        "name": self.stock_fundamentals_agent_name,
                        "type": "agent_reference"
                    }
                }
            )
            print("Agent responded Sucessfully...")

            return response.output_text,conversation_id
        except Exception as e:
            print(f"Failed to chat with stock_fundamental_agent:{e}")
            raise

    def chat_with_stock_price_agent(self,query:str,conversation_id:str | None = None):
            print("Chat Stock Fundamentals Agent...")
            try:
                if not conversation_id:
                    conversation=self.openai_client.conversations.create()
                    conversation_id=conversation.id
                response=self.openai_client.responses.create(
                    input=query,
                    conversation=conversation_id,
                    extra_body={
                        "agent_reference" : {
                            "name": self.stock_price_agent_name,
                            "type": "agent_reference"
                        }
                    }
                )
                print("Agent responded Sucessfully...")
    
                return response.output_text,conversation_id
            except Exception as e:
                print(f"Failed to chat with stock_price_agent:{e}")
                raise

    def chat_with_stock_news_agent(self,query:str,conversation_id:str | None = None):
            print("Chat Stock Fundamentals Agent...")
            try:
                if not conversation_id:
                    conversation=self.openai_client.conversations.create()
                    conversation_id=conversation.id
                response=self.openai_client.responses.create(
                    input=query,
                    conversation=conversation_id,
                    extra_body={
                        "agent_reference" : {
                            "name": self.stock_fundamentals_agent_name,
                            "type": "agent_reference"
                        }
                    }
                )
                print("Agent responded Sucessfully...")
    
                return response.output_text,conversation_id
            except Exception as e:
                print(f"Failed to chat with stock_news_agent:{e}")
                raise
