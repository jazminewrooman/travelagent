# transport_agent.py
"""
Transport‑agent para el Travel Blueprint MCP
-------------------------------------------
• get_iata(city)           -> lista[AirportCandidate]
• search_flights(origin_city, dest_city, ...) -> dict con vuelos + códigos IATA

Requiere:
    export RAPIDAPI_KEY="tu_key_de_rapidapi"
"""

import os
import requests
import functools
from datetime import datetime
from typing import List, TypedDict, Optional
import sys

# --------------------------------------------------------------------
# Tipos ----------------------------------------------------------------
class AirportCandidate(TypedDict):
    code: str          # IATA (e.g. "NRT")
    name: str          # "Narita International Airport"
    distance: float    # Km al centro de la ciudad (aprox.)

class Flight(TypedDict):
    price: float
    currency: str
    airline: str
    dep: str           # "2025‑11‑02T09:00"
    arr: str           # "2025‑11‑03T05:00"
    duration: str      # "14h 30m"
    stops: int

class FlightsResult(TypedDict):
    origin_code: str
    dest_code: str
    flights: List[Flight]

# --------------------------------------------------------------------
# Config ----------------------------------------------------------------
RAPID_KEY: str = os.environ.get("RAPIDAPI_KEY", "")
if not RAPID_KEY:
    raise RuntimeError(
        "❌ Variable de entorno RAPIDAPI_KEY no definida. "
        "Obtén tu key gratuita en https://rapidapi.com"
    )

HEADERS = {
    "X-RapidAPI-Host": "booking-com.p.rapidapi.com",
    "X-RapidAPI-Key": RAPID_KEY,
}

# --------------------------------------------------------------------
# Helpers ----------------------------------------------------------------
@functools.lru_cache(maxsize=256)
def _cached_get(url: str, params_key: str) -> dict:
    """Pequeño wrapper con caché RAM para evitar llamadas repetidas."""
    resp = requests.get(url, headers=HEADERS, params=dict(eval(params_key)), timeout=20)
    resp.raise_for_status()
    return resp.json()

def _price_to_float(price_obj: dict) -> float:
    """Convierte objeto de precio a float."""
    if isinstance(price_obj, dict):
        return float(price_obj.get("value", 0))
    elif isinstance(price_obj, (int, float)):
        return float(price_obj)
    else:
        return 0.0

def _seconds_to_hhmm(seconds: int) -> str:
    """Convierte segundos a formato hh:mm."""
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    return f"{hours}h {minutes}m"

# --------------------------------------------------------------------
# Funciones públicas ---------------------------------------------------
def get_iata(city: str, limit: int = 3) -> List[AirportCandidate]:
    """
    Devuelve hasta 'limit' aeropuertos (IATA) correspondientes a una ciudad.
    Si no encuentra ninguno, retorna lista vacía.
    """
    url = "https://booking-com.p.rapidapi.com/v1/flights/locations"
    params = { "name": city, "locale": "en-us" }
    raw_response = _cached_get(url, str(params))
    
    # Manejar caso donde la respuesta es una lista
    if isinstance(raw_response, list):
        raw = raw_response
    else:
        # Caso normal donde es un diccionario
        raw = raw_response.get("data", [])
    
    candidates: List[AirportCandidate] = []
    for entry in raw:
        if entry.get("type") != "AIRPORT":
            continue

        candidates.append(
            AirportCandidate(
                code=entry.get("code"),
                name=entry.get("name"),
                distance=float(entry.get("distanceToCity.value", 0.0)),
            )
        )
        if len(candidates) >= limit:
            break
    return candidates


def search_flights_booking(
    origin_city: str,
    dest_city: str,
    date_from: str,
    date_to: str,
    max_results: int = 5,
    distinct: bool = True,
) -> FlightsResult:

    adults: int = 1
    currency: str = "USD"
    stops: str = "none"
    cabin_class: str = "ECONOMY"


    """
    Busca vuelos ida/vuelta usando Booking‑com15. Devuelve los 'max_results' más relevantes.

    Parámetros:
        origin_city / dest_city : nombres de ciudad en texto libre ("Mexico City", "Tokyo")
        date_from / date_to     : "YYYY-MM-DD"
        adults                  : nº de pasajeros adultos
        currency                : código ISO (USD, MXN…)
        stops                   : 'none', 'any', '1stop'
        cabin_class             : 'ECONOMY', 'BUSINESS', etc.
    """

    # --- Resolver IATA -------------------------------------------------
    ori_cands = get_iata(origin_city)
    des_cands = get_iata(dest_city)
    if not ori_cands or not des_cands:
        return FlightsResult(origin_code="", dest_code="", flights=[])

    origin_code = ori_cands[0]["code"]
    dest_code = des_cands[0]["code"]

    # --- Consulta de vuelos -------------------------------------------
    url = "https://booking-com.p.rapidapi.com/v1/flights/search"
    params = {
        "from_code": f"{origin_code}.AIRPORT",
        "to_code": f"{dest_code}.AIRPORT",
        "adults": adults,
        "children": "0",
        "order_by": "BEST",
        "locale": "en-us",
        "flight_type": "ROUNDTRIP",
        "cabin_class": cabin_class,
        "currency": currency,
        "depart_date": date_from,
        "return_date": date_to,
    }

    raw = _cached_get(url, str(params))
    print("search_flights kwargs:", raw, file=sys.stderr, flush=True)

    offers = raw.get("flightOffers", [])[:max_results]
    flights: List[Flight] = []

    seen: set[tuple] = set()
    for off in offers:
        segs = off.get("segments", [])
        if not segs:
            continue
        # 1ª pierna de ida y 1ª pierna de vuelta
        dep_iso = segs[0]["legs"][0]["departureTime"][:10]  # '2025-11-02'
        ret_iso = segs[-1]["legs"][0]["departureTime"][:10] # '2025-11-10'

        airline_code = segs[0]["legs"][0]["carriers"][0]    # 'UA', 'NH', etc.
        price_round  = round(_price_to_float(off["priceBreakdown"]["total"]), 0)

        dedup_key = (dep_iso, ret_iso, airline_code, price_round)
        if distinct and dedup_key in seen: 
            continue                   # ← DESCARTA duplicado
        seen.add(dedup_key)
        print("dedup_key:", dedup_key)


        # --- precio --------------------------------------------------
        print("off:", off["priceBreakdown"]["total"]["units"])
        price = _price_to_float(off["priceBreakdown"]["total"]["units"])

        # --- segmentos ida/vuelta -----------------------------------
        segs = off.get("segments", [])
        if not segs:
            continue

        # Tomamos la 1.ª pierna de la ida y la última de la vuelta
        first_leg = segs[0]["legs"][0]
        last_leg  = segs[-1]["legs"][-1]

        dep_time  = first_leg["departureTime"]           # ISO
        arr_time  = last_leg["arrivalTime"]

        # ---- duración total (segundos a hh:mm) ----------------------
        duration  = _seconds_to_hhmm(int(off.get("totalTime", 0)))

        # ---- aerolínea “principal” (la 1.ª del primer tramo) --------
        airline_data = first_leg.get("carriersData", [{}])[0]
        airline_name = airline_data.get("name", "N/A")

        # ---- nº de escalas (piernas‑1, ida + vuelta) ----------------
        stops_out  = max(len(segs[0]["legs"]) - 1, 0)
        stops_back = max(len(segs[-1]["legs"]) - 1, 0)
        total_stops = stops_out + stops_back

        flights.append(
            Flight(
                price=price,
                currency=currency,
                airline=airline_name,
                dep=dep_time,
                arr=arr_time,
                duration=duration,
                stops=total_stops,
            )
        )

    return FlightsResult(origin_code=origin_code, dest_code=dest_code, flights=flights)


# --------------------------------------------------------------------
# Pequeño test manual -------------------------------------------------
if __name__ == "__main__":
    #print("🔎  Buscando IATA para 'Tokyo'…")
    #print(get_iata("New York"))

    print("\n🛫  Buscando vuelos CDMX ↔ Tokyo…\n")
    flights_data = search_flights(
        origin_city="Mexico City",
        dest_city="New York",
        date_from="2025-11-02",
        date_to="2025-11-10",
        adults=1,
        currency="USD",
    )
    from pprint import pprint
    pprint(flights_data)
