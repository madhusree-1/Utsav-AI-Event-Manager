
from typing import TypedDict, Literal
from tools import extract_event_details, save_event
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt, Command

from tools import extract_event_details


# 1. Pydantic Model
class EventDetails(BaseModel):
    customer_name: str
    event_type: str
    event_date: str
    guest_count: int = Field(gt=0)
    location: str
    budget: float = Field(gt=0)
    requirements: list[str]


# 2. Shared State
class EventState(TypedDict, total=False):
    message: str
    event: dict
    approved: bool
    reply: str


# 3. Sales Agent
def sales_agent(state: EventState):
    print("\nSales Agent is running...")

    extracted_data = extract_event_details(state["message"])
    validated_event = EventDetails.model_validate(extracted_data)

    print("Event details collected!")

    return {"event": validated_event.model_dump()}


# 4. Owner Approval Agent
def owner_approval(state: EventState):

    decision = interrupt({
        "question": "Do you approve this event?",
        "event": state["event"]
    })

    approved = str(decision).strip().lower() in ["yes", "y"]

    return {"approved": approved}


# 5. Operations Agent
def operations_agent(state: EventState):

    print("\nOperations Agent is running...")

    event = state["event"]

    save_event(event)

    return {
        "reply": "Event approved and saved successfully!"
    }

# 6. Decline Agent
def decline_agent(state: EventState):

    print("\nEvent was rejected.")

    return {
        "reply": "Event was not approved. No event saved."
    }


# 7. Conditional Routing
def approval_router(state: EventState) -> Literal["operations", "decline"]:

    if state["approved"]:
        return "operations"

    return "decline"


# 8. Build Graph
builder = StateGraph(EventState)

builder.add_node("sales", sales_agent)
builder.add_node("owner_approval", owner_approval)
builder.add_node("operations", operations_agent)
builder.add_node("decline", decline_agent)

builder.add_edge(START, "sales")
builder.add_edge("sales", "owner_approval")

builder.add_conditional_edges(
    "owner_approval",
    approval_router,
    {
        "operations": "operations",
        "decline": "decline"
    }
)

builder.add_edge("operations", END)
builder.add_edge("decline", END)


# 9. Compile with Checkpointer
checkpointer = InMemorySaver()
graph = builder.compile(checkpointer=checkpointer)


# 10. Run Workflow
config = {
    "configurable": {
        "thread_id": "event-001"
    }
}

result = graph.invoke(
    {
        "message": """
        Hi, my name is Ravi.
        I want to organize a birthday party on 25 December 2026.
        Expected guests are 100.
        Location is Hyderabad.
        My budget is 50000 rupees.
        I need decoration and catering.
        """
    },
    config
)


# 11. Human Approval and Resume
if result.get("__interrupt__"):

    approval_data = result["__interrupt__"][0].value

    print("\nOWNER APPROVAL REQUIRED")
    print(approval_data)

    decision = input("\nApprove this event? (yes/no): ")

    result = graph.invoke(
        Command(resume=decision),
        config
    )


print("\nFinal Result:")
print(result)
