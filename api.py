from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from main import verify_connection
from wiki import get_canonical_title, get_page_summary, search_people

app = FastAPI(title="Six-Degrees API")

# Allows your React dev server (usually port 5173) to talk to FastAPI (port 8000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class VerifyRequest(BaseModel):
    person_a: str
    person_b: str
    relation_type: str


@app.get("/")
def root():
    return {"status": "ok", "service": "Six-Degrees API"}


@app.get("/api/search")
def api_search(q: str = Query(..., min_length=2), limit: int = 5):
    try:
        return {"results": search_people(q, limit=limit)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/person")
def api_person(title: str = Query(..., min_length=1)):
    canonical = get_canonical_title(title)
    if not canonical:
        raise HTTPException(status_code=404, detail="Person not found")

    summary = get_page_summary(canonical)
    if not summary:
        raise HTTPException(status_code=404, detail="Person not found")
    return summary

@app.post("/api/verify")
def api_verify(req: VerifyRequest):
    try:
        return verify_connection(req.person_a, req.person_b, req.relation_type)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
