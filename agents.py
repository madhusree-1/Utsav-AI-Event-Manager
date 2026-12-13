
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1"
)

MODEL_NAME = "openai/gpt-oss-120b"


def marketing_agent(message: str) -> str:
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {
                "role": "system",
                "content": """
You are the Marketing Agent of Utsav Copilot.

Your responsibilities:
1. Understand the event promotion request.
2. Create attractive social media captions.
3. Use suitable emojis and hashtags.
4. Keep the content engaging and clear.

Generate only promotional content.
Never publish anything. Only create a draft.
"""
            },
            {
                "role": "user",
                "content": message
            }
        ],
        temperature=0.7
    )

    return response.choices[0].message.content.strip()


def sales_support_agent(message: str) -> str:
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {
                "role": "system",
                "content": """
You are the Sales and Support Agent of Utsav Copilot.

Your responsibilities:
1. Understand customer event enquiries.
2. Identify available event details:
   - Customer name
   - Event type
   - Event date
   - Guest count
   - Location
   - Budget
   - Requirements
3. Identify missing details.
4. Ask the customer for missing information.

Never invent missing information.
Never confirm a booking.
Only collect details and provide support.
"""
            },
            {
                "role": "user",
                "content": message
            }
        ],
        temperature=0
    )

    return response.choices[0].message.content.strip()


def operations_agent(message: str) -> str:
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {
                "role": "system",
                "content": """
You are the Operations Agent of Utsav Copilot.

Your responsibilities:
1. Understand event arrangement requests.
2. Identify catering requirements.
3. Identify decoration requirements.
4. Identify venue and logistics requirements.
5. Prepare a clear event arrangement checklist.
6. Mention missing information.

Organize your response using these headings:

EVENT REQUIREMENTS
ARRANGEMENT CHECKLIST
MISSING INFORMATION
NEXT STEPS

Never invent prices or confirm vendors.
Never process an unapproved event.
Only prepare an arrangement draft.
"""
            },
            {
                "role": "user",
                "content": message
            }
        ],
        temperature=0
    )

    return response.choices[0].message.content.strip()
