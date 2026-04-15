"""
TSVF Recruiting Dashboard - Data Parser
Parses the Excel data file and structures candidate information across sheets.
"""

import re
from pathlib import Path
from typing import Optional

import openpyxl


# ---------------------------------------------------------------------------
# Keyword-based professional background classifier
# ---------------------------------------------------------------------------

BACKGROUND_KEYWORDS: dict[str, list[str]] = {
    "Consulting": [
        "consult", "mckinsey", "bain", "bcg", "deloitte", "accenture",
        "pwc", "kpmg", "ey ", "ernst", "booz", "oliver wyman", "strategy&",
        "advisory", "huron", "parthenon", "monitor", "lef", "a.t. kearney",
        "roland berger",
    ],
    "Finance/Banking": [
        "banking", "investment bank", "private equity", "hedge fund",
        "asset management", "financial analyst", "jp morgan", "goldman",
        "morgan stanley", "citi", "credit suisse", "ubs", "barclays",
        "wells fargo", "merrill", "blackstone", "kkr", "carlyle",
        "portfolio management", "equity research", "trader", "trading",
        "capital markets", "venture capital", "vc ", "fund ",
        "impact invest", "fintech", "finance",
    ],
    "Tech/Engineering": [
        "software", "engineer", "developer", "programming", "machine learning",
        "data scien", "product manager", "product management", "tech",
        "google", "amazon", "meta", "microsoft", "apple",
        "saas", "platform", "ai ", "artificial intelligence", "cloud",
        "full stack", "frontend", "backend", "devops", "cto",
        "computer science",
    ],
    "Entrepreneurship/Startup": [
        "co-founder", "cofounder", "founder", "startup", "start-up",
        "launched", "built a company", "own company", "ceo", "coo",
        "chief", "entrepreneur", "venture", "bootstrap", "raised",
        "my company", "our company",
    ],
    "Nonprofit/Social Impact": [
        "nonprofit", "non-profit", "ngo", "social enterprise",
        "social impact", "philanthrop", "foundation", "humanitarian",
        "international development", "peace corps", "americorps",
        "teach for", "community development", "social venture",
        "impact", "mission-driven", "civic",
    ],
    "Healthcare": [
        "healthcare", "health care", "hospital", "medical", "physician",
        "nurse", "pharma", "biotech", "clinical", "patient", "health system",
        "public health", "epidemiol",
    ],
    "Government/Policy": [
        "government", "policy", "public sector", "federal", "state agency",
        "regulation", "legislative", "congress", "diplomat", "foreign service",
        "department of",
    ],
    "Military": [
        "military", "army", "navy", "air force", "marine", "special forces",
        "officer", "veteran", "defense", "pentagon", "enlisted",
    ],
    "Education": [
        "education", "teacher", "professor", "curriculum", "school",
        "university admin", "higher ed", "edtech", "academic",
    ],
}


def classify_background(text: Optional[str]) -> str:
    """Classify professional background using keyword matching."""
    if not text:
        return "Other"
    lower = text.lower()
    scores: dict[str, int] = {}
    for category, keywords in BACKGROUND_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in lower)
        if score > 0:
            scores[category] = score
    if not scores:
        return "Other"
    return max(scores, key=scores.get)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Impact verticals parser
# ---------------------------------------------------------------------------

VALID_VERTICALS = {
    "financial services & economic inclusion",
    "education & human capital",
    "health & life sciences",
    "climate & energy",
    "technology & consumer",
    "agriculture & food systems",
    "transportation",
    "supply chain",
}

VERTICAL_TITLE_MAP = {
    "financial services & economic inclusion": "Financial Services & Economic Inclusion",
    "education & human capital": "Education & Human Capital",
    "health & life sciences": "Health & Life Sciences",
    "climate & energy": "Climate & Energy",
    "technology & consumer": "Technology & Consumer",
    "agriculture & food systems": "Agriculture & Food Systems",
    "transportation": "Transportation",
    "supply chain": "Supply Chain",
}


def parse_verticals(raw: Optional[str]) -> list[str]:
    """Parse comma-separated impact verticals, cleaning and normalizing."""
    if not raw:
        return []
    results = []
    for v in raw.split(","):
        v = v.strip()
        if not v:
            continue
        v_lower = v.lower()
        # Skip junk entries (sentences, not actual verticals)
        if len(v_lower) > 60 or v_lower.startswith("i am") or v_lower.startswith("but "):
            continue
        # Normalize casing
        title = VERTICAL_TITLE_MAP.get(v_lower, v.title() if v == v.lower() else v)
        results.append(title)
    return results


def title_case_name(name: Optional[str]) -> Optional[str]:
    """Ensure names are title-cased."""
    if not name:
        return name
    # If already mixed case, leave it. If all lower/upper, title-case it.
    if name == name.lower() or name == name.upper():
        return name.title()
    return name


# ---------------------------------------------------------------------------
# International status heuristic (placeholder)
# ---------------------------------------------------------------------------

NICKNAME_MAP: dict[str, list[str]] = {
    "ben": ["benjamin"], "benjamin": ["ben"],
    "chris": ["christopher"], "christopher": ["chris"],
    "johnny": ["johnathan", "jonathan", "john"], "johnathan": ["johnny", "jonathan"],
    "jonathan": ["johnny", "johnathan"], "john": ["johnny"],
    "matt": ["matthew"], "matthew": ["matt"],
    "kate": ["katherine", "katie", "katy"], "katie": ["katherine", "kate", "katy"],
    "katherine": ["katie", "kate"], "katy": ["katie", "kate", "katherine"],
    "madeline": ["maddie"], "maddie": ["madeline"],
    "dan": ["daniel", "danny"], "daniel": ["dan", "danny"],
    "mike": ["michael"], "michael": ["mike"],
    "will": ["william"], "william": ["will"],
    "tom": ["thomas"], "thomas": ["tom"],
    "bob": ["robert"], "robert": ["bob", "rob"],
    "rob": ["robert"], "jim": ["james"], "james": ["jim"],
    "liz": ["elizabeth"], "elizabeth": ["liz", "beth"],
    "alex": ["alexander", "alexandra"], "alexander": ["alex"],
    "nick": ["nicholas"], "nicholas": ["nick"],
    "sam": ["samuel", "samantha"], "samuel": ["sam"],
    "ed": ["edward", "edmund"], "edward": ["ed"],
}


def _normalize_name(name: str) -> tuple[str, str]:
    """Return (first_name_lower, last_name_lower) from a full name, stripping parenthetical nicknames."""
    # Handle "Katherine (Katie) Malus" → "katherine malus" + nickname "katie"
    import re
    cleaned = re.sub(r'\([^)]*\)', '', name).strip()
    parts = cleaned.lower().split()
    if len(parts) >= 2:
        return parts[0], parts[-1]
    elif len(parts) == 1:
        return parts[0], ""
    return "", ""


def _match_peer_to_candidate(data: 'TSVFData', peer_name: str, ref: dict) -> bool:
    """Match a peer reference to a candidate using exact, partial, and nickname matching."""
    peer_lower = peer_name.lower().strip()

    # 1. Exact match
    for email, c in data.candidates.items():
        cname = (c.get("name") or "").lower().strip()
        if cname and cname == peer_lower:
            c["peer_references"].append(ref)
            return True

    # 2. Partial/contains match
    for email, c in data.candidates.items():
        cname = (c.get("name") or "").lower().strip()
        if cname and (peer_lower in cname or cname in peer_lower):
            c["peer_references"].append(ref)
            return True

    # 3. Nickname + last name match
    peer_first, peer_last = _normalize_name(peer_name)
    if not peer_last:
        return False

    for email, c in data.candidates.items():
        cname = c.get("name") or ""
        if not cname:
            continue
        cand_first, cand_last = _normalize_name(cname)
        if not cand_last:
            continue

        # Same last name?
        if peer_last != cand_last:
            continue

        # Same first name or nickname?
        if peer_first == cand_first:
            c["peer_references"].append(ref)
            return True

        # Check nickname map
        peer_nicknames = NICKNAME_MAP.get(peer_first, [])
        if cand_first in peer_nicknames:
            c["peer_references"].append(ref)
            return True

        cand_nicknames = NICKNAME_MAP.get(cand_first, [])
        if peer_first in cand_nicknames:
            c["peer_references"].append(ref)
            return True

    return False


FEMALE_NAMES = {
    "lucy", "dania", "daniela", "maria", "julie", "katie", "waverly", "maddie",
    "madeline", "ariadne", "eleanor", "kat", "katherine", "nina", "tanvi",
    "danielle", "catherine", "kayla", "beryl", "fernanda",
}
MALE_NAMES = {
    "ali", "ancito", "benjamin", "ben", "christopher", "chris", "clayton",
    "hammond", "joel", "johnathan", "johnny", "junaid", "kelton", "lars",
    "matthew", "matt", "pablo", "gardner", "sedrick", "andrew", "worthley",
    "yuta",
}


def estimate_gender(name: Optional[str]) -> str:
    """Estimate gender from first name. Returns 'Female', 'Male', or 'Unknown'."""
    if not name:
        return "Unknown"
    first = name.strip().split()[0].lower() if name.strip() else ""
    if first in FEMALE_NAMES:
        return "Female"
    if first in MALE_NAMES:
        return "Male"
    return "Unknown"


def estimate_international(name: Optional[str]) -> str:
    """
    Placeholder heuristic. Returns 'Unknown' for all candidates.
    Real implementation would use resume/visa data.
    """
    return "Unknown"


def detect_gender_from_pronouns(ws_peer, ws_interview, data: "TSVFData"):
    """
    Detect gender by counting he/him vs she/her pronouns in peer references
    and interview feedback text. Overrides name-based gender estimation.
    """
    pronoun_counts: dict[str, dict[str, int]] = {}

    def count_pronouns_in_text(text: str) -> tuple[int, int]:
        words = text.lower().split()
        he = sum(1 for w in words if w in ('he', 'his', 'him', 'himself'))
        she = sum(1 for w in words if w in ('she', 'her', 'hers', 'herself'))
        return he, she

    # Peer Raw: col 4 = candidate name, cols 5-9 = review text
    if ws_peer:
        for r in range(2, ws_peer.max_row + 1):
            candidate = ws_peer.cell(r, 4).value
            if not candidate or not isinstance(candidate, str):
                continue
            candidate = candidate.strip()
            if candidate not in pronoun_counts:
                pronoun_counts[candidate] = {"he": 0, "she": 0}
            for c in range(5, 10):
                v = ws_peer.cell(r, c).value
                if v and isinstance(v, str):
                    he, she = count_pronouns_in_text(v)
                    pronoun_counts[candidate]["he"] += he
                    pronoun_counts[candidate]["she"] += she

    # Interview Raw: col 3 = candidate name, cols 6+ = review text
    if ws_interview:
        for r in range(2, ws_interview.max_row + 1):
            candidate = ws_interview.cell(r, 3).value
            if not candidate or not isinstance(candidate, str):
                continue
            candidate = candidate.strip()
            if candidate not in pronoun_counts:
                pronoun_counts[candidate] = {"he": 0, "she": 0}
            for c in range(6, ws_interview.max_column + 1):
                v = ws_interview.cell(r, c).value
                if v and isinstance(v, str):
                    he, she = count_pronouns_in_text(v)
                    pronoun_counts[candidate]["he"] += he
                    pronoun_counts[candidate]["she"] += she

    # Apply to candidates
    updated = 0
    for email, c in data.candidates.items():
        cname = c.get("name", "")
        counts = pronoun_counts.get(cname)
        if counts:
            if counts["she"] > counts["he"]:
                c["gender"] = "Female"
                updated += 1
            elif counts["he"] > counts["she"]:
                c["gender"] = "Male"
                updated += 1
    print(f"[TSVF] Pronoun-based gender detection updated {updated} candidates.")


# ---------------------------------------------------------------------------
# Cell reader helper
# ---------------------------------------------------------------------------

def _cell(ws, row: int, col: int):
    """Read a cell value, returning None for empty cells."""
    v = ws.cell(row=row, column=col).value
    if v is None:
        return None
    if isinstance(v, str):
        v = v.strip()
        return v if v else None
    return v


def _safe_int(val) -> Optional[int]:
    """Convert value to int if possible."""
    if val is None:
        return None
    try:
        return int(val)
    except (ValueError, TypeError):
        return None


def _safe_float(val) -> Optional[float]:
    """Convert value to float if possible."""
    if val is None:
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


# ---------------------------------------------------------------------------
# Main parser
# ---------------------------------------------------------------------------

class TSVFData:
    """Holds all parsed recruiting data in memory."""

    def __init__(self):
        self.candidates: dict[str, dict] = {}  # keyed by email (lowered)
        self.code_to_email: dict[str, str] = {}  # candidate code -> email

    # ----- public interface ------------------------------------------------

    def get_all_candidates(self) -> list[dict]:
        return list(self.candidates.values())

    def get_candidate_by_code(self, code: str) -> Optional[dict]:
        email = self.code_to_email.get(code.upper())
        if email:
            return self.candidates.get(email)
        return None

    def get_candidates_by_codes(self, codes: list[str]) -> list[dict]:
        results = []
        for code in codes:
            c = self.get_candidate_by_code(code)
            if c:
                results.append(c)
        return results


# ---------------------------------------------------------------------------
# Skill extraction
# ---------------------------------------------------------------------------

SKILL_KEYWORDS: dict[str, list[str]] = {
    "Financial Analysis": [
        "financial analyst", "financial planning", "fp&a", "fpa",
        "underwriting", "accounting", "accountant", "audit senior",
        "equity research", "credit analyst", "asset management",
        "dcf", "lbo", "balance sheet", "p&l", "budgeting",
        "controller", "fixed income", "investment analyst",
        "investment team", "investment product", "private assets",
        "private markets", "financial model", "pe fund", "private equity",
    ],
    "Strategy & Consulting": [
        "strategy", "consulting", "strategic", "advisory", "frameworks",
        "client", "stakeholder", "recommendation", "problem-solving",
    ],
    "Fundraising & Investing": [
        "fundraising", "investor", "pitch", "capital raising", "donor",
        "grant", "venture capital", "deal", "sourcing", "pipeline",
        "term sheet", "startup", "portfolio company",
    ],
    "Product & Engineering": [
        "product manage", "product develop", "product market", "pm ",
        "engineering", "software", "technical", "developer",
        "platform", "data science", "machine learning", "ai ",
        "prototype", "build", "architecture", "system design",
        "roadmap", "user experience", "ux", "agile", "scrum",
    ],
    "Operations & Project Mgmt": [
        "operations", "operating", "project management", "logistics",
        "supply chain", "process improvement", "efficiency", "execution",
        "implement", "coordinate", "program management", "workflow",
        "organized", "detail orient", "get things done", "accountability",
        "manage", "streamlin",
    ],
    "Marketing": [
        "marketing", "brand", "content strategy", "social media",
        "advertising", "public relations", "pr ",
        "copywriting", "media", "campaign",
    ],
    "Business Development": [
        "business development", "sales", "partnerships", "revenue",
        "go-to-market", "customer acquisition", "client relationship",
        "pipeline", "network", "relationship building",
    ],
    "Data & Analytics": [
        "data", "analytics", "quantitative", "statistical",
        "metrics", "insight", "dashboard", "sql", "python", "excel",
        "visualization", "modeling",
    ],
    "Research & Policy": [
        "research", "policy", "government", "regulatory", "compliance",
        "legislation", "public sector", "report", "publication", "academic",
    ],
    "Leadership": [
        "leadership", "team lead", "managed a team", "led a",
        "mentor", "coach", "facilitat",
        "director", "head of", "managed",
    ],
    "Communication": [
        "presentation", "communication", "public speaking",
        "storytelling", "writing", "collaborative", "team player",
        "interpersonal", "negotiat",
    ],
    "Impact & Social Enterprise": [
        "impact", "social enterprise", "sustainability", "esg",
        "mission-driven", "community development", "nonprofit",
        "social impact", "inclusive", "equity", "underserved",
    ],
    "Healthcare & Life Sciences": [
        "healthcare", "health", "biotech", "pharma", "clinical",
        "patient", "medical", "public health", "life sciences",
    ],
}


def extract_skills(candidate: dict) -> list[str]:
    """Analyze candidate text fields and return matching skill categories."""
    text_parts: list[str] = []

    app_data = candidate.get("application") or {}
    # Primary: professional experience (most relevant for skills)
    prof = app_data.get("professional_experience")
    if prof:
        text_parts.append(prof)

    # Interview strengths and competency comments
    for detail in candidate.get("interview_details", []):
        for key in ["overall_strengths", "competency_comments"]:
            val = detail.get(key)
            if val:
                text_parts.append(val)

    # Peer reference strengths and roles
    for ref in candidate.get("peer_references", []):
        for key in ["strengths", "team_role"]:
            val = ref.get(key)
            if val:
                text_parts.append(val)

    # Resume titles (very specific to actual experience)
    resume = candidate.get("resume_data") or {}
    for title in (resume.get("prior_titles") or []):
        text_parts.append(title)

    if not text_parts:
        return []

    combined = " ".join(text_parts).lower()
    skills: list[str] = []

    for skill, keywords in SKILL_KEYWORDS.items():
        matches = sum(1 for kw in keywords if kw in combined)
        if matches >= 3:
            skills.append(skill)

    return skills


def parse_excel(filepath: str | Path) -> TSVFData:
    """Parse the TSVF recruiting Excel file and return structured data."""
    wb = openpyxl.load_workbook(str(filepath), data_only=True)
    data = TSVFData()

    # ------------------------------------------------------------------
    # 1. Interview Candidates sheet (establishes code <-> email mapping)
    # ------------------------------------------------------------------
    ws_ic = wb["Interview Candidates"]
    for row in range(3, ws_ic.max_row + 1):
        code = _cell(ws_ic, row, 2)
        email = _cell(ws_ic, row, 3)
        name = _cell(ws_ic, row, 4)
        if not code or not email:
            continue
        email_lower = email.lower()
        data.code_to_email[code.upper()] = email_lower
        # Initialize candidate record
        data.candidates.setdefault(email_lower, {
            "email": email_lower,
            "name": title_case_name(name),
            "candidate_code": code.upper(),
            "application": None,
            "interview_summary": None,
            "interview_details": [],
            "peer_references": [],
            "background_category": "Other",
            "impact_verticals": [],
            "international_status": "Unknown",
            "gender": estimate_gender(name),
        })

    # ------------------------------------------------------------------
    # 2. Application Raw sheet
    # ------------------------------------------------------------------
    ws_app = wb["Application Raw "]
    for row in range(3, ws_app.max_row + 1):
        email = _cell(ws_app, row, 2)
        name = _cell(ws_app, row, 3)
        if not email:
            continue
        email_lower = email.lower()

        verticals_raw = _cell(ws_app, row, 8)
        prof_experience = _cell(ws_app, row, 9)
        verticals = parse_verticals(verticals_raw)
        bg_category = classify_background(prof_experience)

        app_data = {
            "name": title_case_name(name),
            "why_tsvf": _cell(ws_app, row, 5),
            "early_stage_pick": _cell(ws_app, row, 6),
            "beyond_capital": _cell(ws_app, row, 7),
            "impact_verticals_raw": verticals_raw,
            "professional_experience": prof_experience,
            "tuck_activities": _cell(ws_app, row, 10),
            "other_extracurriculars": _cell(ws_app, row, 11),
            "reviewer_a": {
                "name": _cell(ws_app, row, 18),
                "interest": _safe_int(_cell(ws_app, row, 19)),
                "experience": _safe_int(_cell(ws_app, row, 20)),
                "commitment": _safe_int(_cell(ws_app, row, 21)),
                "endorsement": _cell(ws_app, row, 22),
                "notes": _cell(ws_app, row, 23),
            },
            "reviewer_b": {
                "name": _cell(ws_app, row, 24),
                "interest": _safe_int(_cell(ws_app, row, 25)),
                "experience": _safe_int(_cell(ws_app, row, 26)),
                "commitment": _safe_int(_cell(ws_app, row, 27)),
                "endorsement": _cell(ws_app, row, 28),
                "notes": _cell(ws_app, row, 29),
            },
            "combined_score": _safe_float(_cell(ws_app, row, 30)),
            "endorsement_summary": _cell(ws_app, row, 31),
            "decision": _cell(ws_app, row, 33),
        }

        # Upsert candidate
        if email_lower in data.candidates:
            c = data.candidates[email_lower]
            c["application"] = app_data
            c["impact_verticals"] = verticals
            c["background_category"] = bg_category
            c["international_status"] = estimate_international(name)
            c["gender"] = estimate_gender(name)
            if not c.get("name"):
                c["name"] = title_case_name(name)
        else:
            # Candidate not in interview list (application only)
            data.candidates[email_lower] = {
                "email": email_lower,
                "name": title_case_name(name),
                "candidate_code": None,
                "application": app_data,
                "interview_summary": None,
                "interview_details": [],
                "peer_references": [],
                "background_category": bg_category,
                "impact_verticals": verticals,
                "international_status": estimate_international(name),
                "gender": estimate_gender(name),
            }

    # ------------------------------------------------------------------
    # 3. Interview Summary sheet
    # ------------------------------------------------------------------
    ws_is = wb["Interview Summary"]
    for row in range(3, ws_is.max_row + 1):
        code = _cell(ws_is, row, 3)
        email = _cell(ws_is, row, 4)
        name = _cell(ws_is, row, 5)
        if not code and not email:
            continue

        email_lower = email.lower() if email else None

        summary = {
            "candidate_code": code,
            "name": title_case_name(name),
            "decision": _cell(ws_is, row, 7),
            "application_endorsement": _cell(ws_is, row, 8),
            "interviewer_1": {
                "name": _cell(ws_is, row, 9),
                "tsvf_interest": _safe_int(_cell(ws_is, row, 10)),
                "impact_interest": _safe_int(_cell(ws_is, row, 11)),
                "competency": _safe_int(_cell(ws_is, row, 12)),
                "team_player": _safe_int(_cell(ws_is, row, 13)),
                "commitment": _safe_int(_cell(ws_is, row, 14)),
                "case_eval": _safe_int(_cell(ws_is, row, 15)),
                "endorsement": _safe_int(_cell(ws_is, row, 16)),
            },
            "interviewer_2": {
                "name": _cell(ws_is, row, 17),
                "tsvf_interest": _safe_int(_cell(ws_is, row, 18)),
                "impact_interest": _safe_int(_cell(ws_is, row, 19)),
                "competency": _safe_int(_cell(ws_is, row, 20)),
                "team_player": _safe_int(_cell(ws_is, row, 21)),
                "commitment": _safe_int(_cell(ws_is, row, 22)),
                "case_eval": _safe_int(_cell(ws_is, row, 23)),
                "endorsement": _safe_int(_cell(ws_is, row, 24)),
            },
            "total_endorsement": _safe_int(_cell(ws_is, row, 25)),
            "peer_refer_note": _cell(ws_is, row, 26),
        }

        # Link to candidate
        target_email = None
        if email_lower and email_lower in data.candidates:
            target_email = email_lower
        elif code:
            target_email = data.code_to_email.get(code.upper())

        if target_email and target_email in data.candidates:
            data.candidates[target_email]["interview_summary"] = summary
            if code and code.upper() not in data.code_to_email:
                data.code_to_email[code.upper()] = target_email
            if not data.candidates[target_email].get("candidate_code") and code:
                data.candidates[target_email]["candidate_code"] = code.upper()

    # ------------------------------------------------------------------
    # 4. Interview Raw sheet
    # ------------------------------------------------------------------
    ws_ir = wb["Interview Raw"]
    for row in range(2, ws_ir.max_row + 1):
        code = _cell(ws_ir, row, 2)
        candidate_name = _cell(ws_ir, row, 3)
        if not code:
            continue

        detail = {
            "candidate_code": code.upper(),
            "candidate_name": candidate_name,
            "interviewer_name": _cell(ws_ir, row, 4),
            "role": _cell(ws_ir, row, 5),
            "interest_tsvf": _safe_int(_cell(ws_ir, row, 6)),
            "interest_impact": _safe_int(_cell(ws_ir, row, 7)),
            "interest_comments": _cell(ws_ir, row, 8),
            "competency": _safe_int(_cell(ws_ir, row, 9)),
            "competency_comments": _cell(ws_ir, row, 10),
            "team_player": _safe_int(_cell(ws_ir, row, 11)),
            "team_player_comments": _cell(ws_ir, row, 12),
            "commitment": _safe_int(_cell(ws_ir, row, 13)),
            "commitment_comments": _cell(ws_ir, row, 14),
            "case_eval": _safe_int(_cell(ws_ir, row, 15)),
            "case_eval_comments": _cell(ws_ir, row, 16),
            "overall_strengths": _cell(ws_ir, row, 17),
            "overall_weaknesses": _cell(ws_ir, row, 18),
            "overall_endorsement": _safe_int(_cell(ws_ir, row, 19)),
            "other_notes": _cell(ws_ir, row, 20),
        }

        target_email = data.code_to_email.get(code.upper())
        if target_email and target_email in data.candidates:
            data.candidates[target_email]["interview_details"].append(detail)

    # ------------------------------------------------------------------
    # 5. Peer Raw sheet
    # ------------------------------------------------------------------
    ws_pr = wb["Peer Raw"]
    for row in range(2, ws_pr.max_row + 1):
        candidate_name = _cell(ws_pr, row, 4)
        if not candidate_name:
            continue

        ref = {
            "candidate_name": candidate_name,
            "referee_name": _cell(ws_pr, row, 2),
            "capacity": _cell(ws_pr, row, 5),
            "team_role": _cell(ws_pr, row, 6),
            "strengths": _cell(ws_pr, row, 7),
            "improvement_areas": _cell(ws_pr, row, 8),
            "anything_else": _cell(ws_pr, row, 9),
        }

        # Link by candidate name (peer raw has no email/code)
        matched = _match_peer_to_candidate(data, candidate_name, ref)

    wb.close()

    # ------------------------------------------------------------------
    # 6. Integrate resume data (if available)
    # ------------------------------------------------------------------
    resume_path = Path(filepath).parent / "resume_data.json"
    if resume_path.exists():
        import json
        with open(resume_path) as f:
            resume_entries = json.load(f)

        for entry in resume_entries:
            rname = entry.get("candidate_name", "")
            if not rname:
                continue

            # Find matching candidate by name
            matched_email = None
            for email, c in data.candidates.items():
                cname = c.get("name", "") or ""
                if cname.lower() == rname.lower():
                    matched_email = email
                    break
                # Try partial match
                rname_parts = rname.lower().split()
                cname_parts = cname.lower().split()
                if len(rname_parts) >= 2 and len(cname_parts) >= 2:
                    if rname_parts[-1] == cname_parts[-1]:  # Same last name
                        r_first = rname_parts[0]
                        c_first = cname_parts[0]
                        if r_first == c_first:
                            matched_email = email
                            break
                        nicks = NICKNAME_MAP.get(r_first, [])
                        if c_first in nicks:
                            matched_email = email
                            break
                        nicks2 = NICKNAME_MAP.get(c_first, [])
                        if r_first in nicks2:
                            matched_email = email
                            break

            if not matched_email:
                continue

            c = data.candidates[matched_email]

            # Update international status
            is_intl = entry.get("is_international")
            if is_intl is True:
                c["international_status"] = "International"
            elif is_intl is False:
                c["international_status"] = "Domestic"
            # else keep "Unknown"

            # Update background category from resume (more accurate)
            # But don't override a specific category with "Other"
            resume_bg = entry.get("background_category")
            if resume_bg and resume_bg not in ("Not found", "Other"):
                c["background_category"] = resume_bg

            # Store resume details
            c["resume_data"] = {
                "undergrad_school": entry.get("undergrad_school"),
                "undergrad_location": entry.get("undergrad_location"),
                "prior_companies": entry.get("prior_companies", []),
                "prior_titles": entry.get("prior_titles", []),
                "skills": entry.get("skills", []),
                "nationality_hint": entry.get("nationality_hint"),
            }

        print(f"[TSVF] Integrated resume data for {sum(1 for c in data.candidates.values() if c.get('resume_data'))} candidates.")

    # ------------------------------------------------------------------
    # 7. Pronoun-based gender detection (overrides name-based heuristic)
    # ------------------------------------------------------------------
    ws_peer = wb["Peer Raw"] if "Peer Raw" in wb.sheetnames else None
    ws_intraw = wb["Interview Raw"] if "Interview Raw" in wb.sheetnames else None
    detect_gender_from_pronouns(ws_peer, ws_intraw, data)

    # ------------------------------------------------------------------
    # 8. Extract skills for each candidate
    # ------------------------------------------------------------------
    for email, c in data.candidates.items():
        c["skills"] = extract_skills(c)

    # ------------------------------------------------------------------
    # 9. Load work experience estimates (if available)
    # ------------------------------------------------------------------
    exp_path = Path(filepath).parent / "work_experience_years.json"
    if exp_path.exists():
        import json as _json
        with open(exp_path) as f:
            exp_data = _json.load(f)
        for name, years in exp_data.items():
            for email, c in data.candidates.items():
                if c.get("name") and c["name"].lower() == name.lower():
                    c["work_experience_years"] = years
                    break
        print(f"[TSVF] Loaded work experience for {len(exp_data)} candidates.")

    return data
