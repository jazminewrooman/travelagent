from datetime import datetime
import requests
import os
import functools
from typing import Optional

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
    resp = requests.get(url, headers=HEADERS, params=dict(eval(params_key)), timeout=20)
    resp.raise_for_status()
    return resp.json()

def _days_between(d1: str, d2: str) -> int:
    try:
        n = (datetime.strptime(d2, "%Y-%m-%d") - datetime.strptime(d1, "%Y-%m-%d")).days
        return n if n > 0 else 1
    except Exception:
        return 1

def _to_float(x) -> Optional[float]:
    try:
        return float(x)
    except Exception:
        return None

def _value_index(review_score: Optional[float], nightly: Optional[float]) -> float:
    # índice simple: más alto = mejor relación calidad/precio
    if not review_score or not nightly or nightly <= 0:
        return 0.0
    # escala heurística:  (review [0..10]) / precio por noche -> multiplicamos por 10 para algo legible
    return round((review_score / nightly) * 10.0, 4)

def search_hotels_booking(
        destination: str, 
        date_from: str,     
        date_to: str, 
        budget: float,
        adults: int = 1,
        rooms: int = 1,
        locale: str = "en-us",
        currency: str = "USD"
    ) -> dict:
    city = destination
    checkin, checkout = date_from, date_to
    budget_str = str(budget).replace("$", "").replace("USD", "").replace("dollars", "").replace("bucks", "").strip()
    nights = _days_between(date_from, date_to)

    try:
        total_budget = float(budget_str)
        max_price_per_night = total_budget / nights
    except:
        max_price_per_night = None

    # Paso 1: Obtener el dest_id
    location_url = "https://booking-com.p.rapidapi.com/v1/hotels/locations"
    location_query = {"name": city, "locale": "en-us"}
    try:
        location_response = requests.get(location_url, headers=HEADERS, params=location_query)
        location_data = location_response.json()
        dest_id = location_data[0]["dest_id"]
        if not dest_id:
            return {"lodging": [], "meta": {"error": "Missing dest_id", "destination": destination}}
    except Exception as e:
        return {"lodging": [], "meta": {"error": f"dest_id lookup failed: {e}", "destination": destination}}


    search_url = "https://booking-com.p.rapidapi.com/v1/hotels/search"
    search_query = {
        "checkin_date": checkin,
        "checkout_date": checkout,
        "dest_type": "city",
        "units": "metric",
        "room_number": "1",
        "adults_number": "1",
        "order_by": "popularity",
        "dest_id": dest_id,
        "locale": "en-us",
        "filter_by_currency": "USD"
    }

    response = requests.get(search_url, headers=HEADERS, params=search_query)
    hotels = response.json().get("result", [])
    filtered = []

    for h in hotels:
        price = h.get("min_total_price")
        print("price: ", price)
        hotel_id = h.get("hotel_id") or h.get("id")
        if hotel_id in filtered:
            continue
        if max_price_per_night and price and price > max_price_per_night:
            continue
        review = _to_float(h.get("review_score"))
        address = h.get("address")
        url = h.get("url") or h.get("property_url") or h.get("hotel_url")  # distintos campos según la versión de la API
        name = h.get("hotel_name") or h.get("name")

        filtered.append({
            "hotel_id": hotel_id,
            "name": name,
            "price_total": price,
            "price_nightly": max_price_per_night,
            "review_score": review,
            "address": address,
            "url": url,
            "nights": nights,
            "currency": currency,
            "value_index": _value_index(review, max_price_per_night),
        })
        if len(filtered) >= 5:
            break

    filtered.sort(key=lambda x: (-x.get("value_index", 0.0), x.get("price_total") or 1e12))
    return {
        "lodging": filtered,
        "meta": {
            "destination": destination,
            "date_from": date_from,
            "date_to": date_to,
            "nights": nights,
            "currency": currency,
            "filters": {
                "budget_total_usd": budget, 
                "adults": adults, 
                "rooms": rooms
            },
            "source": "booking-rapidapi",
        }
    }

