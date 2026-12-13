
from typing import Literal

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt, Command

from team_state import TeamState
from supervisor import supervisor_node
from agents import (
    marketing_agent,
    sales_support_agent,
    operations_agent
)


# ---------------------------------
# 1. MARKETING AGENT NODE
# ---------------------------------

def marketing_node(state: TeamState):

    print("\nMarketing Agent is working...")

    caption = marketing_agent(state["message"])

    print("\nGenerated Marketing Content:")
    print(caption)

    return {
        "post": caption,
        "final_response": "Marketing content generated successfully."
    }


# ---------------------------------
# 2. SALES AGENT NODE
# ---------------------------------

def sales_node(state: TeamState):

    print("\nSales Agent is working...")

    reply = sales_support_agent(state["message"])

    print("\nSales Agent Response:")
    print(reply)

    return {
        "reply": reply,
        "final_response": "Customer enquiry processed."
    }


# ---------------------------------
# 3. OPERATIONS AGENT NODE
# ---------------------------------

def operations_node(state: TeamState):

    print("\nOperations Agent is waiting for approval...")

    decision = interrupt({
        "message": "Owner approval required.",
        "task": state["message"]
    })

    if str(decision).strip().lower() not in ["yes", "y"]:

        print("\nOwner rejected the request.")

        return {
            "approved": False,
            "final_response": "Operations task rejected by owner."
        }

    print("\nOwner approved the request!")

    result = operations_agent(state["message"])

    print("\nOperations Plan:")
    print(result)

    return {
        "approved": True,
        "invoice": {
            "arrangement_draft": result
        },
        "final_response": "Approved arrangement draft prepared."
    }


# ---------------------------------
# 4. SUPERVISOR ROUTING
# ---------------------------------

def route_to_agent(
    state: TeamState
) -> Literal["marketing", "sales", "operations"]:

    return state["next_agent"]


# ---------------------------------
# 5. BUILD LANGGRAPH
# ---------------------------------

builder = StateGraph(TeamState)

builder.add_node("supervisor", supervisor_node)
builder.add_node("marketing", marketing_node)
builder.add_node("sales", sales_node)
builder.add_node("operations", operations_node)


# Starting point
builder.add_edge(START, "supervisor")


# Conditional routing
builder.add_conditional_edges(
    "supervisor",
    route_to_agent,
    {
        "marketing": "marketing",
        "sales": "sales",
        "operations": "operations"
    }
)


# Ending points
builder.add_edge("marketing", END)
builder.add_edge("sales", END)
builder.add_edge("operations", END)


# ---------------------------------
# 6. CHECKPOINTER AND COMPILE
# ---------------------------------

checkpointer = InMemorySaver()

team_graph = builder.compile(
    checkpointer=checkpointer
)


# ---------------------------------
# 7. EXECUTION
# ---------------------------------

if __name__ == "__main__":

    message = input("\nEnter your request: ")

    config = {
        "configurable": {
            "thread_id": "utsav-event-001"
        }
    }

    result = team_graph.invoke(
        {
            "message": message
        },
        config
    )

    # Human-in-the-loop approval
    if result.get("__interrupt__"):

        approval_data = result["__interrupt__"][0].value

        print("\nOWNER APPROVAL REQUIRED")
        print(approval_data)

        decision = input("\nApprove this request? (yes/no): ")

        result = team_graph.invoke(
            Command(resume=decision),
            config
        )

    print("\n========== FINAL RESULT ==========")
    print(result)
