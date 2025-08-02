# activity_agent.py
from shared_context import shared_data

def suggest_activities():
    destination = shared_data.get("destination")
    if destination:
        return [
            {"activity": "Tango Show", "price": 50, "currency": "USD"},
            {"activity": "Recoleta Tour", "price": 20, "currency": "USD"},
        ]
    return []
