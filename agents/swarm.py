# swarm.py
from lodging_agent import LodgingAgent
from transport_agent import suggest_transport
from activity_agent import suggest_activities
from shared_context import shared_data

def run_swarm():
    print("🚀 Starting AI Swarm...")
    lodging_agent = LodgingAgent(api_key="f1b1cde5e5msh315241d2a40ac28p1298cajsn2725b0eb7168")
    lodging_agent.run(shared_data)
    results = {
        "lodging": "",
        "transport": suggest_transport(),
        "activities": suggest_activities()
    }

    print("\n🧾 Travel Plan:")
    for section, items in shared_data.items():
        if section == "budget" or section == "destination":
            continue  # Skip the budget and dates sections
        print(f"\n🔸 {section.capitalize()}:")
        for item in items:
            print(f"   - {item}")    
    return results

if __name__ == "__main__":
    output = run_swarm()
    print("\n🧾 Travel Plan:")
    for section, items in output.items():
        print(f"\n🔸 {section.capitalize()}:")
        for item in items:
            print(f"   - {item}")
