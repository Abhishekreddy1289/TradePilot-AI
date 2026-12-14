import os
import sys
import finnhub
from langchain_azure_ai.chat_models import AzureAIOpenAIApiChatModel
from azure.identity import InteractiveBrowserCredential
from dotenv import load_dotenv

sys.path.append(
    os.path.dirname(os.path.dirname(os.path.abspath(__name__)))
)
load_dotenv()

class Trade:
    def __init__(self):
        self.project_endpoint=os.getenv("PROJECT_ENDPOINT")
        self.model_deployment_name=os.getenv("MODEL_DEPLOYMENT_NAME")
        if not self.project_endpoint or not self.model_deployment_name:
            raise ValueError("Missing Azure Project Endpoint and Model Deployment Name")
        
        self.finnhub_api=os.getenv("FINNHUB_API_KEY")
        if not self.finnhub_api:
            raise ValueError("Missing finnhub API")

        self.finnhub_client=finnhub.Client(api_key=self.finnhub_api)
        self.llm = AzureAIOpenAIApiChatModel(
            project_endpoint=self.project_endpoint,
            credential=InteractiveBrowserCredential(),
            model=self.model_deployment_name,
            use_responses_api=False
        )

