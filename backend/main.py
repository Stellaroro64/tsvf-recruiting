"""
TSVF Recruiting Dashboard - FastAPI Backend
"""

from collections import Counter
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from data_parser import parse_excel, TSVFData

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(title="TSVF Recruiting Dashboard API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Load data on startup
# ---------------------------------------------------------------------------

DATA_PATH = Path(__file__).parent / "data.xlsx"
db: TSVFData | None = None


@app.on_event("startup")
def load_data():
    global db
    db = parse_excel(DATA_PATH)
    print(f"[TSVF] Loaded {len(db.candidates)} candidates, "
          f"{len(db.code_to_email)} with interview codes.")


def _get_db() -> TSVFData:
    if db is None:
        raise HTTPException(status_code=503, detail="Data not loaded yet")
    return db


# ---------------------------------------------------------------------------
# Helper: build candidate summary (light version for list endpoint)
# ---------------------------------------------------------------------------

def _candidate_summary(c: dict) -> dict:
    app_data = c.get("application") or {}
    interview = c.get("interview_summary") or {}

    # Determine overall decision: interview decision > application decision
    decision = interview.get("decision") or app_data.get("decision")
    # "Interview" means they were selected for interview but calibration hasn't been recorded
    if decision == "Interview":
        decision = "Pending"

    return {
        "code": c.get("candidate_code") or "",
        "email": c["email"],
        "name": c.get("name"),
        "background_category": c.get("background_category", "Other"),
        "impact_verticals": c.get("impact_verticals", []),
        "is_international": c.get("international_status") == "International",
        "international_status": c.get("international_status", "Unknown"),
        "application_score": app_data.get("combined_score"),
        "application_endorsement": app_data.get("endorsement_summary"),
        "application_decision": app_data.get("decision"),
        "interview_decision": interview.get("decision"),
        "interview_total_endorsement": interview.get("total_endorsement"),
        "decision": decision,
        "has_interview": c.get("interview_summary") is not None,
        "peer_reference_count": len(c.get("peer_references", [])),
        "skills": c.get("skills", []),
        "work_experience_years": c.get("work_experience_years"),
    }


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health():
    d = _get_db()
    return {
        "status": "ok",
        "candidates_loaded": len(d.candidates),
        "interview_candidates": len(d.code_to_email),
    }


class DecisionUpdate(BaseModel):
    decision: str  # Accept, Discussion, Decline


@app.put("/api/candidates/{code}/decision")
def update_decision(code: str, body: DecisionUpdate):
    d = _get_db()
    candidate = d.get_candidate_by_code(code)
    if not candidate:
        raise HTTPException(status_code=404, detail=f"Candidate '{code}' not found")
    interview = candidate.get("interview_summary")
    if interview:
        interview["decision"] = body.decision
    else:
        candidate.setdefault("interview_summary", {})["decision"] = body.decision
    return {"status": "ok", "code": code, "decision": body.decision}


class InternationalUpdate(BaseModel):
    status: str  # International, Domestic, Unknown


@app.put("/api/candidates/{code}/international")
def update_international(code: str, body: InternationalUpdate):
    d = _get_db()
    candidate = d.get_candidate_by_code(code)
    if not candidate:
        raise HTTPException(status_code=404, detail=f"Candidate '{code}' not found")
    candidate["international_status"] = body.status
    return {"status": "ok", "code": code, "international_status": body.status}


@app.get("/api/export")
def export_csv():
    """Export all candidates with current decisions as CSV."""
    import csv
    import io
    from fastapi.responses import StreamingResponse

    d = _get_db()
    candidates = d.get_all_candidates()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Name", "Email", "Candidate Code", "Decision",
        "Background", "International Status",
        "Impact Verticals", "Skills",
        "Application Score", "Application Endorsement",
        "Interview Total Endorsement",
    ])

    for c in sorted(candidates, key=lambda x: (x.get("name") or "").lower()):
        if not c.get("candidate_code"):
            continue
        app_data = c.get("application") or {}
        interview = c.get("interview_summary") or {}
        decision = interview.get("decision") or app_data.get("decision")
        if decision == "Interview":
            decision = "Pending"

        writer.writerow([
            c.get("name", ""),
            c.get("email", ""),
            c.get("candidate_code", ""),
            decision or "",
            c.get("background_category", ""),
            c.get("international_status", ""),
            ", ".join(c.get("impact_verticals", [])),
            ", ".join(c.get("skills", [])),
            app_data.get("combined_score", ""),
            app_data.get("endorsement_summary", ""),
            interview.get("total_endorsement", ""),
        ])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=tsvf_candidates_export.csv"},
    )


@app.get("/api/candidates")
def list_candidates():
    d = _get_db()
    candidates = d.get_all_candidates()
    summaries = [_candidate_summary(c) for c in candidates]
    # Sort: candidates with codes first, then alphabetically
    # Only return candidates with interview codes (the ones being evaluated)
    summaries = [s for s in summaries if s["code"]]
    summaries.sort(key=lambda x: (x["name"] or "").lower())
    return summaries


@app.get("/api/candidates/{code}")
def get_candidate(code: str):
    d = _get_db()
    candidate = d.get_candidate_by_code(code)
    if not candidate:
        raise HTTPException(status_code=404, detail=f"Candidate with code '{code}' not found")

    app_data = candidate.get("application") or {}
    interview = candidate.get("interview_summary") or {}
    interview_details = candidate.get("interview_details") or []
    peers = candidate.get("peer_references") or []

    decision = interview.get("decision") or app_data.get("decision")
    if decision == "Interview":
        decision = "Pending"

    # Build application_review (Reviewer A & B)
    application_review = []
    rev_a = app_data.get("reviewer_a") or {}
    if isinstance(rev_a, dict) and rev_a.get("name"):
        application_review.append({
            "reviewer": rev_a["name"],
            "scores": {
                "Interest": rev_a.get("interest", 0) or 0,
                "Experience/Skills": rev_a.get("experience", 0) or 0,
                "Commitment": rev_a.get("commitment", 0) or 0,
            },
            "endorsement": rev_a.get("endorsement", ""),
            "notes": rev_a.get("notes", "") or "",
        })
    rev_b = app_data.get("reviewer_b") or {}
    if isinstance(rev_b, dict) and rev_b.get("name"):
        application_review.append({
            "reviewer": rev_b["name"],
            "scores": {
                "Interest": rev_b.get("interest", 0) or 0,
                "Experience/Skills": rev_b.get("experience", 0) or 0,
                "Commitment": rev_b.get("commitment", 0) or 0,
            },
            "endorsement": rev_b.get("endorsement", ""),
            "notes": rev_b.get("notes", "") or "",
        })

    # Build interview_feedback from interview_details (raw)
    interview_feedback = []
    for ir in interview_details:
        interview_feedback.append({
            "interviewer": ir.get("interviewer_name", ""),
            "role": ir.get("role", ""),
            "category_scores": {
                "TSVF Interest": ir.get("interest_tsvf", 0) or 0,
                "Impact Interest": ir.get("interest_impact", 0) or 0,
                "Competencies": ir.get("competency", 0) or 0,
                "Team Player": ir.get("team_player", 0) or 0,
                "Commitment": ir.get("commitment", 0) or 0,
                "Case Eval": ir.get("case_eval", 0) or 0,
            },
            "endorsement": ir.get("overall_endorsement", 0) or 0,
            "strengths": ir.get("overall_strengths", "") or "",
            "weaknesses": ir.get("overall_weaknesses", "") or "",
            "comments": " | ".join(filter(None, [
                ir.get("interest_comments"),
                ir.get("competency_comments"),
                ir.get("team_player_comments"),
                ir.get("commitment_comments"),
                ir.get("case_eval_comments"),
            ])),
            "other_notes": ir.get("other_notes", "") or "",
        })

    # Build peer_references
    peer_refs = []
    for p in peers:
        parts = []
        if p.get("capacity"): parts.append(f"Capacity: {p['capacity']}")
        if p.get("team_role"): parts.append(f"Team Role: {p['team_role']}")
        if p.get("strengths"): parts.append(f"Strengths: {p['strengths']}")
        if p.get("improvement_areas"): parts.append(f"Areas for improvement: {p['improvement_areas']}")
        if p.get("anything_else"): parts.append(f"Other: {p['anything_else']}")
        peer_refs.append({
            "referee": p.get("referee_name", ""),
            "feedback": "\n\n".join(parts),
        })

    return {
        "code": candidate.get("candidate_code", ""),
        "name": candidate.get("name"),
        "email": candidate.get("email"),
        "decision": decision,
        "background_category": candidate.get("background_category", "Other"),
        "is_international": candidate.get("international_status") == "International",
        "international_status": candidate.get("international_status", "Unknown"),
        "impact_verticals": candidate.get("impact_verticals", []),
        "professional_experience": app_data.get("professional_experience", ""),
        "application_answers": {
            "why_tsvf": app_data.get("why_tsvf", "") or "",
            "early_stage_company": app_data.get("early_stage_pick", "") or "",
            "beyond_capital": app_data.get("beyond_capital", "") or "",
            "tuck_activities": app_data.get("tuck_activities", "") or "",
            "other_extracurriculars": app_data.get("other_extracurriculars", "") or "",
        },
        "application_review": application_review,
        "interview_feedback": interview_feedback,
        "peer_references": peer_refs,
        "skills": candidate.get("skills", []),
        "resume_data": candidate.get("resume_data"),
    }


@app.get("/api/team-analysis")
def team_analysis(selected: str = Query(..., description="Comma-separated candidate codes")):
    d = _get_db()
    codes = [c.strip().upper() for c in selected.split(",") if c.strip()]
    if not codes:
        raise HTTPException(status_code=400, detail="No candidate codes provided")

    candidates = d.get_candidates_by_codes(codes)
    if not candidates:
        raise HTTPException(status_code=404, detail="No matching candidates found")

    found_codes = [c.get("candidate_code") for c in candidates if c.get("candidate_code")]
    missing_codes = [c for c in codes if c not in found_codes]

    # --- Impact verticals distribution ---
    all_verticals: list[str] = []
    verticals_to_names: dict[str, list[str]] = {}
    for c in candidates:
        for v in c.get("impact_verticals", []):
            all_verticals.append(v)
            verticals_to_names.setdefault(v, []).append(c.get("name", "Unknown"))
    verticals_dist = dict(Counter(all_verticals).most_common())

    # --- Background distribution ---
    backgrounds = [c.get("background_category", "Other") for c in candidates]
    background_dist = dict(Counter(backgrounds).most_common())
    bg_to_names: dict[str, list[str]] = {}
    for c in candidates:
        bg = c.get("background_category", "Other")
        bg_to_names.setdefault(bg, []).append(c.get("name", "Unknown"))

    # --- Skills/experience summary ---
    experiences = []
    for c in candidates:
        app_data = c.get("application") or {}
        exp = app_data.get("professional_experience")
        if exp:
            experiences.append({
                "name": c.get("name"),
                "code": c.get("candidate_code"),
                "background": c.get("background_category"),
                "experience_snippet": exp[:300] + "..." if len(exp) > 300 else exp,
            })

    # --- Gender breakdown ---
    female_names = [c.get("name", "?") for c in candidates if c.get("gender") == "Female"]
    male_names = [c.get("name", "?") for c in candidates if c.get("gender") == "Male"]
    gender_unknown_names = [c.get("name", "?") for c in candidates if c.get("gender") == "Unknown"]

    # --- International ratio ---
    intl_names = [c.get("name", "?") for c in candidates if c.get("international_status") == "International"]
    domestic_names = [c.get("name", "?") for c in candidates if c.get("international_status") == "Domestic"]
    unknown_names = [c.get("name", "?") for c in candidates if c.get("international_status") == "Unknown"]
    international_count = len(intl_names)
    domestic_count = len(domestic_names)
    unknown_count = len(unknown_names)

    # --- Skills distribution ---
    all_skills: list[str] = []
    skills_to_names: dict[str, list[str]] = {}
    for c in candidates:
        for s in c.get("skills", []):
            all_skills.append(s)
            skills_to_names.setdefault(s, []).append(c.get("name", "Unknown"))
    skills_dist = dict(Counter(all_skills).most_common())

    # --- Gap analysis ---
    all_possible_verticals = {
        "Financial Services & Economic Inclusion",
        "Education & Human Capital",
        "Health & Life Sciences",
        "Climate & Environment",
        "Food & Agriculture",
        "Workforce Development",
        "Housing & Community Development",
        "Technology & Digital Inclusion",
        "Gender Equity & Empowerment",
        "Racial Equity & Justice",
    }
    all_possible_backgrounds = {
        "Consulting", "Finance/Banking", "Tech/Engineering",
        "Nonprofit/Social Impact", "Healthcare", "Government/Policy",
        "Education", "Other",
    }

    # Verticals present (normalize for comparison)
    present_verticals_lower = {v.lower() for v in all_verticals}
    missing_verticals = [
        v for v in sorted(all_possible_verticals)
        if not any(pv in v.lower() or v.lower() in pv for pv in present_verticals_lower)
    ]

    present_backgrounds = set(backgrounds)
    missing_backgrounds = sorted(all_possible_backgrounds - present_backgrounds - {"Other"})

    # --- Work experience ---
    exp_list = [(c.get("name", "?"), c.get("work_experience_years", 0)) for c in candidates]
    avg_exp = sum(y for _, y in exp_list if y) / max(len([y for _, y in exp_list if y]), 1)

    return {
        "team_size": len(candidates),
        "avg_work_experience": round(avg_exp, 1),
        "work_experience_details": [{"name": n, "years": y} for n, y in sorted(exp_list, key=lambda x: -(x[1] or 0))],
        "impact_verticals": verticals_dist,
        "verticals_to_names": verticals_to_names,
        "background_distribution": background_dist,
        "bg_to_names": bg_to_names,
        "gender_breakdown": {
            "female": {"count": len(female_names), "names": female_names},
            "male": {"count": len(male_names), "names": male_names},
            "unknown": {"count": len(gender_unknown_names), "names": gender_unknown_names},
        },
        "international_breakdown": {
            "international": {"count": international_count, "names": intl_names},
            "domestic": {"count": domestic_count, "names": domestic_names},
            "tbd": {"count": unknown_count, "names": unknown_names},
        },
        "skills_distribution": skills_dist,
        "skills_to_names": skills_to_names,
        "gaps": {
            "backgrounds": missing_backgrounds,
        },
    }
