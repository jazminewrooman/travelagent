import spacy
import dateparser
import re
from dateparser.search import search_dates
from typing import Dict, List
from .shared_context import shared_data
from utils.mcp_tool import tool

class TripParserAgent:
    def __init__(self):
        self.nlp = spacy.load("en_core_web_sm")

    def extract_dates(self, text: str):
        # Buscar patrones como "Nov 2 to Nov 10" o "from Nov 2 to Nov 10"
        range_pattern = r"(?:from|between)?\s*(\w+\s+\d{1,2})\s*(?:to|and|-)\s*(\w+\s+\d{1,2})"
        match = re.search(range_pattern, text, flags=re.IGNORECASE)
        if match:
            start_raw, end_raw = match.groups()
            start = dateparser.parse(start_raw, settings={"PREFER_DATES_FROM": "future"})
            end = dateparser.parse(end_raw, settings={"PREFER_DATES_FROM": "future"})
            if start and end:
                return [start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")]
        # fallback: busca cualquier fecha suelta
        dates = []
        for res in re.findall(r"\b(?:\w+\s+\d{1,2}(?:,\s*\d{4})?)\b", text):
            parsed = dateparser.parse(res, settings={"PREFER_DATES_FROM": "future"})
            if parsed:
                dates.append(parsed.strftime("%Y-%m-%d"))
        return dates[:2]

    def extract_destination(self, doc) -> str:
        destinations: List[str] = []
        i = 0
        while i < len(doc.ents):
            ent = doc.ents[i]
            if ent.label_ == "GPE":
                destination = ent.text
                # Ver si el siguiente también es GPE para fusionarlos
                j = i + 1
                while j < len(doc.ents) and doc.ents[j].label_ == "GPE":
                    destination += " " + doc.ents[j].text
                    j += 1
                destinations.append(destination)
                i = j
            else:
                i += 1
        return destinations[0] if destinations else None

    @tool(
        name="parse_trip",
        description="Extrae destino, fechas y presupuesto del prompt.",
        parameters={
            "prompt": {"type": "string", "description": "Instrucción del usuario"}
        }
    )
    def parse(self, user_input: str) -> Dict:
        doc = self.nlp(user_input)
        destination = self.extract_destination(doc)

        budget = None
        for ent in doc.ents:
            if ent.label_ == "MONEY":
                budget = ent.text
                break

        dates = self.extract_dates(user_input)

        shared_data.update({
            "destination": destination,
            "dates": dates,
            "budget": budget
        })

        return {
            "destination": destination,
            "dates": dates[:2],
            "budget": budget
        }

