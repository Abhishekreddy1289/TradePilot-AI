
import os
import sys
import json

from azure.ai.projects import AIProjectClient
from azure.identity import InteractiveBrowserCredential
from dotenv import load_dotenv

sys.path.append(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

from agents.stock_fundamentals import StockFundamentalsAssistant

load_dotenv()

project_client = AIProjectClient(
    endpoint=os.getenv("PROJECT_ENDPOINT"),
    credential=InteractiveBrowserCredential()
)


def chat_with_stock_fundamentals_agent(
    openai_client,
    conversation_id: str,
    user_query: str
):
    print(f"\nUser Query: {user_query}")

    response = openai_client.responses.create(
        input=user_query,
        conversation=conversation_id
    )

    while True:
        function_outputs = []

        for item in response.output:

            if item.type == "function_call":

                tool_name = item.name
                arguments = json.loads(item.arguments)

                print(f"\nExecuting Tool: {tool_name}")
                print(f"Arguments: {arguments}")

                result = StockFundamentalsAssistant().execute_stock_tool(
                    tool_name=tool_name,
                    arguments=arguments
                )

                function_outputs.append({
                    "type": "function_call_output",
                    "call_id": item.call_id,
                    "output": json.dumps(result, default=str)
                })

        if not function_outputs:
            print("\nAgent Response:")
            print(response.output_text)
            return response.output_text

        response = openai_client.responses.create(
            input=function_outputs,
            conversation=conversation_id
        )


def main():

    with project_client.get_openai_client(
        agent_name="stock-fundamentals-assistant"
    ) as openai_client:

        conversation = openai_client.conversations.create()
        conversation_id = conversation.id

        while True:

            user_query = input("\nEnter your query: ").strip()

            if user_query.lower() in ("exit", "bye", "quit"):
                print("Goodbye!")
                break

            if not user_query:
                continue

            chat_with_stock_fundamentals_agent(
                openai_client=openai_client,
                conversation_id=conversation_id,
                user_query=user_query
            )


if __name__ == "__main__":
    main()
