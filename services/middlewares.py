from langchain.agents.middleware import wrap_model_call
from langchain_core.messages import HumanMessage
from langchain_core.messages.utils import count_tokens_approximately

def create_news_context_middleware(max_tokens:int = 4000):

    @wrap_model_call
    def trim_news_context(request,handler):

        #Messages supplied to the model
        #The system prompt is maintained separately.
        messages = request.messages

        if not messages:
            return handler(request)

        # STEP 1: Group messages into complete user turns
        turns = []
        current_turn = []

        for message in messages:

            if isinstance(message, HumanMessage):
                if current_turn:
                    turns.append(current_turn)
                current_turn = [message]
            else:
                if current_turn:
                    current_turn.append(message)
        if current_turn:
            turns.append(current_turn)

        if not turns:
            return handler(request)

        #STEP 2: Always preserve the latest complete turn
        latest_turn = turns[-1]
        latest_tokens = count_tokens_approximately(latest_turn)

        # STEP 3: If latest turn exceeds budget
        #Keep it complete. Never cut its tool execution.

        if latest_tokens > max_tokens:
            print(
                f"WARNING: Latest execution contains "
                f"{latest_tokens} approximate tokens. "
                f"Preserving the entire latest execution."
            )
            return handler(
                request.override(messages=latest_turn)
            )

        # STEP 4: Add older complete turns if they fit
        selected_turns = [latest_turn]
        for previous_turn in reversed(turns[:-1]):

            candidate = (
                previous_turn + [
                    message for turn in selected_turns for message in turn
                ]
            )
            candidate_tokens = count_tokens_approximately(candidate)

            if candidate_tokens <= max_tokens:
                selected_turns.insert(0,previous_turn)
            else:
                break

        # STEP 5: Flatten selected turns
        trimmed_messages = [
            message for turn in selected_turns for message in turn
        ]

        print("\n========== CONTEXT MANAGEMENT ==========")

        print("Original messages:", len(messages))
        print("Retained messages:", len(trimmed_messages))

        print(
            "Original approximate tokens:",
            count_tokens_approximately(messages)
        )

        print(
            "Retained approximate tokens:",
            count_tokens_approximately(trimmed_messages)
        )

        print("========================================\n")

        # STEP 6: override only the model request
        return handler(
            request.override(
                messages=trimmed_messages
            )
        )
    return trim_news_context