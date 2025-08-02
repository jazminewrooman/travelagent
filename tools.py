#from utils.basic_ruter import tool
from agents.trip_parser import TripParserAgent
from agents.transport_agent import search_flights_booking
from agents.lodging_agent   import search_hotels_booking
from mcp.server.fastmcp import FastMCP
from utils.utils import _unwrap_kwargs
import datetime as _dt
from mistralai import Mistral

mcp = FastMCP("travel-agent")

@mcp.tool()
async def parse_trip(user_prompt: str):
    """Devuelve {"origin": …, "destination": …, "depart_date": …, …}"""
    agent = TripParserAgent()
    return agent.parse(user_prompt)

def _normalize_flight_args(kwargs: dict):
    """Acepta varias claves y devuelve las 4 requeridas por search_flights_booking."""
    origin_city = (
        kwargs.get("origin_city")
        or kwargs.get("origin")
        or kwargs.get("from_city")
        or kwargs.get("from")
    )
    dest_city = (
        kwargs.get("dest_city")
        or kwargs.get("destination_city")
        or kwargs.get("destination")
        or kwargs.get("to_city")
        or kwargs.get("to")
    )

    # Fechas: acepta 'date_from'/'date_to' o 'depart'/'return'/'return_'
    date_from = (
        kwargs.get("date_from")
        or kwargs.get("depart")
        or kwargs.get("departure")
        or kwargs.get("depart_date")
    )

    date_to = (
        kwargs.get("date_to")
        or kwargs.get("return_")   # por si ya lo pusiste así para evitar la palabra reservada
        or kwargs.get("return")    # llega del JSON; Python lo recibe en kwargs sin problema
        or kwargs.get("return_date")
    )

    missing = [k for k, v in {
        "origin_city": origin_city,
        "dest_city": dest_city,
        "date_from": date_from,
        "date_to": date_to,
    }.items() if not v]

    return origin_city, dest_city, date_from, date_to, missing

def _normalize_hotel_args(kwargs: dict):
    dest_city = (
        kwargs.get("dest_city")
        or kwargs.get("destination_city")
        or kwargs.get("destination")
        or kwargs.get("to_city")
        or kwargs.get("to")
    )
    date_from = (
        kwargs.get("date_from")
        or kwargs.get("depart")
        or kwargs.get("departure")
        or kwargs.get("depart_date")
    )
    date_to = (
        kwargs.get("date_to")
        or kwargs.get("return_")   # por si ya lo pusiste así para evitar la palabra reservada
        or kwargs.get("return")    # llega del JSON; Python lo recibe en kwargs sin problema
        or kwargs.get("return_date")
    )
    budget: str = (
        kwargs.get("budget")
        or kwargs.get("usd")
        or kwargs.get("dollars")
        or kwargs.get("bucks")
    )
    missing = [k for k, v in {
        "dest_city": dest_city,
        "date_from": date_from,
        "date_to": date_to,
        "budget": budget
    }.items() if not v]

    return dest_city, date_from, date_to, budget, missing

@mcp.tool()
async def search_flights(**kwargs):
    """Llama a Booking y devuelve una lista de ofertas deduplicadas."""
    origin_city, dest_city, date_from, date_to, missing = _normalize_flight_args(_unwrap_kwargs(kwargs))
    if missing:
        # Devuelve un error claro y autoexplicativo al cliente
        return {
            "error": "missing_required_parameters",
            "missing": missing,
            "hint": {
                "required": ["origin_city", "dest_city", "date_from", "date_to"],
                "accepted_aliases": {
                    "origin_city": ["origin", "from_city", "from"],
                    "dest_city": ["destination_city", "destination", "to_city", "to"],
                    "date_from": ["depart", "departure", "depart_date"],
                    "date_to": ["return_", "return", "return_date"],
                }
            }
        }

    # Si tu función real admite extras, pásalos en **opts; si no, omítelos
    # por ahora sólo pasamos los 4 requeridos para evitar el TypeError
    return search_flights_booking(origin_city, dest_city, date_from, date_to)

@mcp.tool()
async def search_hotels(**kwargs):
    destination, date_from, date_to, budget, missing = _normalize_hotel_args(kwargs)
    print("date_from", date_from)
    print("date_to", date_to)
    print("missing", missing)
    print("budget", budget)
    if missing:
        # Devuelve un error claro y autoexplicativo al cliente
        return {
            "error": "missing_required_parameters",
            "missing": missing,
            "hint": {
                "required": ["destination", "date_from", "date_to"],
                "accepted_aliases": {
                    "destination": ["destination_city", "destination", "to_city", "to"],
                    "date_from": ["depart", "departure", "depart_date"],
                    "date_to": ["return_", "return", "return_date"],
                    "budget": ["budget", "usd", "dollars", "bucks"]
                }
            }
        }


    return search_hotels_booking(destination, date_from, date_to, budget)

@mcp.tool()
async def allocate_budget_from_trip(
    total_budget: float,
    date_from: str,
    date_to: str,
    dest_city: str,
    user_prompt: str = "",
    date_format: str = "%Y-%m-%d"
) -> str:
    """
    Asigna partidas del presupuesto total (USD) para vuelos, hotel, etc.
    • Devuelve **SOLO** un JSON minificado con:  
      flights, lodging_per_night, activities, local_transport, food_misc, buffer, notes
    • La suma (flights + lodging_per_night × nights + restantes) ≤ total_budget
    """

    try:
        nights = max(1, (_dt.datetime.strptime(date_to, date_format) -
                         _dt.datetime.strptime(date_from, date_format)).days)
    except Exception:
        nights = 1

    prompt = (
        f"""
        You are a JSON generator and you need to allocate the budget for a trip. I will give you a travel scenario and you must return **only** a single, flat JSON object with exactly these keys, no comments, no extra keys:
        ```json
        {{
        "flights": <float>,
        "lodging_per_night": <float>,
        "activities": <float>,
        "local_transport": <float>,
        "food_misc": <float>,
        "buffer": <float>,
        "notes": "<string>"
        }}
        All numeric values must be floats. The notes field is a short English explanation (maximum 40 words).
        Do not nest anything, do not wrap the JSON in markdown, and do not add any other fields.
        Travel scenario:
        Total budget: {total_budget} USD
        Nights: {nights}
        Dates: {date_from} → {date_to}
        Destination city: {dest_city}
        Extra context: {user_prompt or "n/a"}
        Respond with the JSON object and nothing else. Try to use the entire available budget. Assume that the most expensive part of a trip is ALWAYS the flights and the hotel.
        """.strip()    
    )
    client = Mistral(api_key="I8g8KcZUsqfL14FMaPslsW8MZI79IYf7")
    chat_response = client.chat.complete(
        model= "mistral-large-latest",
        messages = [
            {
                "role": "user",
                "content": prompt,
            },
        ]
    )
    return chat_response.choices[0].message.content

if __name__ == "__main__":
    mcp.run(transport="stdio")