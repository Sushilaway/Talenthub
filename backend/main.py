from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field
from typing import List, Optional
from bson import ObjectId
from bson.errors import InvalidId
import re
from datetime import datetime

# ─── App ────────────────────────────────────────────────────
app = FastAPI(title="TalentHub API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],        # Allow frontend (any origin for local dev)
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── MongoDB connection ──────────────────────────────────────
MONGO_URL = "mongodb://localhost:27017"
client = AsyncIOMotorClient(MONGO_URL)
db = client["talenthub"]
candidates_col = db["candidates"]

# ─── Helper ─────────────────────────────────────────────────
def fix_id(doc) -> dict:
    """Convert ObjectId to string so JSON can serialize it."""
    doc["id"] = str(doc.pop("_id"))
    return doc

# ─── Schemas ────────────────────────────────────────────────
class CandidateIn(BaseModel):
    name: str
    email: Optional[str] = ""
    phone: Optional[str] = ""
    role: Optional[str] = ""
    company: Optional[str] = ""
    experience: Optional[float] = 0
    skills: Optional[List[str]] = []
    education: Optional[str] = ""
    linkedin: Optional[str] = ""
    notes: Optional[str] = ""

class CandidateOut(CandidateIn):
    id: str
    added_at: Optional[str] = ""

class BulkImport(BaseModel):
    candidates: List[CandidateIn]

class JDMatchRequest(BaseModel):
    jd_text: str
    min_score: Optional[int] = 30

# ─── Routes ─────────────────────────────────────────────────

@app.get("/")
async def root():
    return {"message": "TalentHub API is running ✅", "docs": "/docs"}


# --- CREATE one candidate ---
@app.post("/candidates", response_model=CandidateOut, status_code=201)
async def create_candidate(candidate: CandidateIn):
    doc = candidate.model_dump()
    doc["added_at"] = datetime.utcnow().isoformat()
    result = await candidates_col.insert_one(doc)
    doc["id"] = str(result.inserted_id)
    doc.pop("_id", None)
    return doc


# --- BULK import ---
@app.post("/candidates/bulk", status_code=201)
async def bulk_import(payload: BulkImport):
    if not payload.candidates:
        raise HTTPException(400, "No candidates provided")
    docs = []
    for c in payload.candidates:
        d = c.model_dump()
        d["added_at"] = datetime.utcnow().isoformat()
        docs.append(d)
    result = await candidates_col.insert_many(docs)
    return {"inserted": len(result.inserted_ids)}


# --- GET all candidates (with optional search) ---
@app.get("/candidates", response_model=List[CandidateOut])
async def get_candidates(search: Optional[str] = Query(None)):
    query = {}
    if search:
        regex = {"$regex": search, "$options": "i"}
        query = {"$or": [
            {"name": regex}, {"email": regex}, {"role": regex},
            {"company": regex}, {"skills": regex}, {"notes": regex}
        ]}
    cursor = candidates_col.find(query).sort("added_at", -1)
    results = []
    async for doc in cursor:
        results.append(fix_id(doc))
    return results


# --- GET single candidate ---
@app.get("/candidates/{candidate_id}", response_model=CandidateOut)
async def get_candidate(candidate_id: str):
    try:
        oid = ObjectId(candidate_id)
    except InvalidId:
        raise HTTPException(400, "Invalid ID format")
    doc = await candidates_col.find_one({"_id": oid})
    if not doc:
        raise HTTPException(404, "Candidate not found")
    return fix_id(doc)


# --- UPDATE candidate ---
@app.put("/candidates/{candidate_id}", response_model=CandidateOut)
async def update_candidate(candidate_id: str, candidate: CandidateIn):
    try:
        oid = ObjectId(candidate_id)
    except InvalidId:
        raise HTTPException(400, "Invalid ID format")
    update_data = candidate.model_dump()
    result = await candidates_col.find_one_and_update(
        {"_id": oid},
        {"$set": update_data},
        return_document=True
    )
    if not result:
        raise HTTPException(404, "Candidate not found")
    return fix_id(result)


# --- DELETE candidate ---
@app.delete("/candidates/{candidate_id}")
async def delete_candidate(candidate_id: str):
    try:
        oid = ObjectId(candidate_id)
    except InvalidId:
        raise HTTPException(400, "Invalid ID format")
    result = await candidates_col.delete_one({"_id": oid})
    if result.deleted_count == 0:
        raise HTTPException(404, "Candidate not found")
    return {"deleted": True, "id": candidate_id}


# --- DELETE all candidates ---
@app.delete("/candidates")
async def delete_all_candidates():
    result = await candidates_col.delete_many({})
    return {"deleted": result.deleted_count}


# --- JD MATCHER ---
@app.post("/match")
async def match_candidates(payload: JDMatchRequest):
    """Score every candidate against the job description and return ranked results."""

    def tokenize(text: str) -> List[str]:
        text = (text or "").lower()
        text = re.sub(r"[^a-z0-9+#.\s]", " ", text)
        return [w for w in text.split() if len(w) > 1]

    jd_tokens = set(tokenize(payload.jd_text))
    if not jd_tokens:
        raise HTTPException(400, "JD text is empty or too short")

    # Extract required experience from JD (e.g. "5+ years")
    exp_match = re.search(r"(\d+)\+?\s*year", payload.jd_text, re.IGNORECASE)
    required_exp = int(exp_match.group(1)) if exp_match else None

    all_candidates = []
    async for doc in candidates_col.find({}):
        all_candidates.append(fix_id(doc))

    scored = []
    for c in all_candidates:
        # Build candidate text blob
        c_text = " ".join([
            c.get("name", ""),
            c.get("role", ""),
            c.get("company", ""),
            " ".join(c.get("skills", [])),
            c.get("education", ""),
            c.get("notes", ""),
        ])
        c_tokens = set(tokenize(c_text))

        hits = 0
        matched_skills = []

        # Skills match (weighted x3)
        for skill in c.get("skills", []):
            skill_tokens = set(tokenize(skill))
            if skill_tokens & jd_tokens:
                hits += 3
                matched_skills.append(skill)

        # General token overlap
        common = c_tokens & jd_tokens
        hits += len([t for t in common if len(t) > 2])

        # Experience bonus
        if required_exp is not None and (c.get("experience") or 0) >= required_exp:
            hits += 2

        max_possible = len(c.get("skills", [])) * 3 + len(jd_tokens) + 2
        score = min(100, round((hits / max(max_possible, 1)) * 200))

        if score >= payload.min_score:
            scored.append({**c, "score": score, "matched_skills": matched_skills})

    scored.sort(key=lambda x: x["score"], reverse=True)
    return {"total": len(scored), "results": scored}


# --- STATS ---
@app.get("/stats")
async def get_stats():
    total = await candidates_col.count_documents({})
    with_linkedin = await candidates_col.count_documents({"linkedin": {"$ne": ""}})

    pipeline_exp = [{"$group": {"_id": None, "avg": {"$avg": "$experience"}}}]
    exp_result = await candidates_col.aggregate(pipeline_exp).to_list(1)
    avg_exp = round(exp_result[0]["avg"], 1) if exp_result else 0

    pipeline_skills = [{"$unwind": "$skills"}, {"$group": {"_id": "$skills"}}]
    skills_list = await candidates_col.aggregate(pipeline_skills).to_list(None)
    unique_skills = len(skills_list)

    return {
        "total": total,
        "avg_experience": avg_exp,
        "with_linkedin": with_linkedin,
        "unique_skills": unique_skills,
    }
