import os
import json
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1"
)

MODEL_NAME = "openai/gpt-oss-120b"


def extract_event_details(message: str) -> dict:

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {
                "role": "system",
                "content": """
                You are the Sales Agent of Utsav Copilot.

                Extract these details from the customer message:
                customer_name, event_type, event_date,
                guest_count, location, budget, requirements.

                Return ONLY valid JSON.
                Do not invent missing information.
                """
            },
            {
                "role": "user",
                "content": message
            }
        ]
    )

    result = response.choices[0].message.content

    return json.loads(result)

import os
import csv

def save_event(event: dict, path: str = "data/events.csv"):

    os.makedirs("data", exist_ok=True)

    fields = [
        "customer_name",
        "event_type",
        "event_date",
        "guest_count",
        "location",
        "budget",
        "requirements"
    ]

    file_exists = os.path.exists(path)

    with open(path, "a", newline="", encoding="utf-8") as file:

        writer = csv.DictWriter(file, fieldnames=fields)

        if not file_exists:
            writer.writeheader()

        row = event.copy()
        row["requirements"] = ", ".join(row["requirements"])

        writer.writerow(row)

    print(f"Event saved successfully: {path}")
