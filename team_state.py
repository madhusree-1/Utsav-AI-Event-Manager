
from typing import TypedDict, Optional, Any


class TeamState(TypedDict, total=False):
    # Original user request
    message: str

    # Supervisor decides which agent should work
    next_agent: str

    # Sales Agent collects customer event details
    order: dict

    # Owner approval status
    approved: bool

    # Agents' outputs
    post: str
    reply: str
    invoice: dict

    # Final response
    final_response: str
