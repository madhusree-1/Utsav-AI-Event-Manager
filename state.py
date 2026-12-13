from typing import TypedDict


class EventState(TypedDict):

    customer_name: str
    event_type: str
    guest_count: int
    budget: float


event_data: EventState = {

    "customer_name": "Ravi",
    "event_type": "Birthday",
    "guest_count": 100,
    "budget": 50000.0
}


print("Shared State:")
print(event_data)

print("\nCustomer Name:")
print(event_data["customer_name"])