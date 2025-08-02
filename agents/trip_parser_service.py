# trip_parser_service.py

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List
from agents.trip_parser import TripParserAgent

app = FastAPI()
agent = TripParserAgent()

class Query(BaseModel):
    message: str

@app.get("/")
def root():
    return {"message": "Trip Parser Agent is running."}

@app.post("/parse")
def parse_trip(query: Query):
    result = agent.parse(query.message)
    return JSONResponse(content=result)
