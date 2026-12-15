
import requests
import json

URL = "http://127.0.0.1:8000/trade-assistant"

conversation_id = None

print("=" * 60)
print("          TRADE AI ASSISTANT")
print("=" * 60)
print("Type 'exit', 'bye', or 'quit' to stop.\n")


while True:

    user_query = input("\nEnter Your Query: ").strip()

    if user_query.lower() in ("exit", "bye", "quit"):
        print("\nGoodbye!")
        break

    if not user_query:
        print("Please enter a valid query.")
        continue

    payload = {
        "user_query": user_query
    }

    if conversation_id:
        payload["conversation_id"] = conversation_id

    full_response = ""
    event_type = None

    try:

        with requests.post(
            URL,
            json=payload,
            stream=True,
            timeout=(10, 300)
        ) as response:

            if response.status_code != 200:
                print("\nAPI Error:", response.status_code)
                print("Details:", response.text)
                continue

            print("\n" + "-" * 60)
            print("TRADE AI RESPONSE")
            print("-" * 60)

            for line in response.iter_lines(decode_unicode=True):

                if not line:
                    continue

                line = line.strip()

                if line.startswith("event:"):

                    event_type = line.split(":", 1)[1].strip()

                elif line.startswith("data:"):

                    raw_data = line.split(":", 1)[1].strip()

                    try:
                        data = json.loads(raw_data)
                    except json.JSONDecodeError:
                        print("\nInvalid event data:", raw_data)
                        continue

                    # 1. Conversation event
                    if event_type == "conversation":
                        conversation_id = data.get("conversation_id")
                        request_id = data.get("request_id")

                        print("\nConversation ID:", conversation_id)
                        print("Request ID:", request_id)

                        print("\nAssistant: ", end="", flush=True)

                    # 2. Token event
                    elif event_type == "token":

                        token = data.get("token", "")

                        full_response += token

                        print(token, end="", flush=True)

                    # 3. Complete event
                    elif event_type == "complete":

                        print("\n\n" + "=" * 60)
                        print("FINAL RESPONSE")
                        print("=" * 60)

                        print(data.get("final_response"))

                        print("\nConversation ID:", data.get("conversation_id"))
                        print("Request ID:", data.get("request_id"))
                        print("Execution Time:", data.get("execution_time"), "seconds")
                        print("Status:", data.get("status"))

                    # 4. Error event
                    elif event_type == "error":

                        print("\n\nAgent Error:")
                        print(data.get("message"))

                        print("Status:", data.get("status"))

                    # 5. Unexpected event
                    else:

                        print(
                            "\nUnexpected SSE Event:",
                            event_type,
                            data
                        )

            print("\n" + "-" * 60)

    except requests.exceptions.Timeout:
        print("\nRequest timed out.")

    except requests.exceptions.ConnectionError:
        print("\nUnable to connect to Trade AI API.")

    except requests.exceptions.RequestException as e:
        print("\nRequest Error:", str(e))

    except KeyboardInterrupt:
        print("\n\nInterrupted by user.")
        break
