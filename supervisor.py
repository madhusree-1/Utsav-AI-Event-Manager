
from typing import Literal
from openai import OpenAI
from dotenv import load_dotenv
import os
from team_state import TeamState

from team_state import TeamState

load_dotenv()

client = OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1"
)

MODEL_NAME = "openai/gpt-oss-120b"


def supervisor_agent(message: str) -> str:
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {
                "role": "system",
                        "content": """

        You are the Supervisor Agent of Utsav Copilot.

        Classify the user's PRIMARY INTENTION.

        IMPORTANT ROUTING RULES:

        1. sales:
        - User wants to book an event.
        - User asks about booking or reservation.
        - User provides event details like date, guests,
            location or budget.
        - User asks about booking status or event enquiry.

        2. marketing:
        - User wants Instagram captions.
        - User wants promotional content.
        - User asks for advertisements or social media posts.

        3. operations:
        - User explicitly asks to arrange or manage
            catering, decoration, venue or logistics.
        - User asks to execute event arrangements.

        IMPORTANT:
        - Event booking and collecting event details = sales.
        - Actual event arrangements = operations.
        - Do not classify based only on words like
        "birthday", "guests", "Hyderabad" or "event".

        Return ONLY one word:
        sales, marketing, or operations.

        """
            },
            {"role": "user", "content": message}
        ],
        temperature=0
    )

    agent = response.choices[0].message.content.strip().lower()

    allowed_agents = {"marketing", "sales", "operations"}

    if agent not in allowed_agents:
        raise ValueError(f"Invalid agent selected: {agent}")

    return agent

def supervisor_node(state: TeamState) -> dict:
    selected_agent = supervisor_agent(state["message"])

    print(f"\nSupervisor assigned task to: {selected_agent}")

    return {
        "next_agent": selected_agent
    }


if __name__ == "__main__":
    user_message = input("Enter your request: ")

    state: TeamState = {
        "message": user_message
    }

    updated_state = supervisor_node(state)
    state.update(updated_state)

    print("\nUpdated Team State:")
    print(state)



