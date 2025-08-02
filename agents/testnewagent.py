from lodging_agent import LodgingAgent

if __name__ == "__main__":
    agent = LodgingAgent(api_key="f1b1cde5e5msh315241d2a40ac28p1298cajsn2725b0eb7168")
    contexto = {
        "destination": "New York",
        "dates": ["2024-11-01", "2024-11-05"],
        "budget": "600"
    }
    resultado = agent.run(contexto)
    print(resultado["lodging"])
