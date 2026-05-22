from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime
import csv
import math
import re
import sqlite3
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "data" / "tickets.db"
SAMPLE_CSV = ROOT / "data" / "sample_tickets.csv"


CATEGORY_RULES = {
    "Heat/Hot Water": ["no heat", "hot water", "boiler", "cold", "heating", "radiator"],
    "Plumbing": ["leak", "pipe", "toilet", "sink", "drain", "flood", "water dripping", "ceiling wet"],
    "Electrical": ["electric", "power", "light", "flicker", "outlet", "circuit", "spark"],
    "Pests": ["rodent", "mouse", "mice", "rat", "roach", "cockroach", "bedbug", "pest"],
    "Mold": ["mold", "mildew", "black spots", "humidity"],
    "Elevator": ["elevator", "lift", "stuck between floors"],
    "Door/Lock": ["lock", "door", "key", "latch", "cannot enter"],
    "Safety": ["smoke", "alarm", "gas", "fire", "carbon monoxide", "danger", "injury"],
    "Noise": ["noise", "loud", "vibration", "mechanical sound"],
    "Appliance": ["refrigerator", "fridge", "oven", "stove", "washer", "dryer"],
}

TEAM_MAP = {
    "Heat/Hot Water": "HVAC / Boiler Team",
    "Plumbing": "Plumbing Team",
    "Electrical": "Electrical Team",
    "Pests": "Pest Control Vendor",
    "Mold": "Environmental Health / Maintenance",
    "Elevator": "Elevator Contractor",
    "Door/Lock": "Locksmith / Security",
    "Safety": "Safety Officer / Building Engineer",
    "Noise": "Building Engineer",
    "Appliance": "Appliance Vendor",
    "General": "Property Operations",
}

EMERGENCY_TERMS = [
    "gas",
    "fire",
    "smoke",
    "flood",
    "sparking",
    "stuck",
    "entire building",
    "cannot enter",
    "no heat",
    "no hot water",
    "baby",
    "elderly",
    "injury",
]


@dataclass
class TriageResult:
    category: str
    urgency: str
    responsible_team: str
    missing_information: list[str]
    suggested_next_action: str
    checklist: list[str]
    tenant_reply: str
    similar_cases: list[dict]

    def to_dict(self) -> dict:
        return {
            "category": self.category,
            "urgency": self.urgency,
            "responsible_team": self.responsible_team,
            "missing_information": self.missing_information,
            "suggested_next_action": self.suggested_next_action,
            "checklist": self.checklist,
            "tenant_reply": self.tenant_reply,
            "similar_cases": self.similar_cases,
        }


@dataclass
class DocumentWorkflowResult:
    workflow_type: str
    summary: str
    extracted_fields: dict
    risk_flags: list[str]
    action_checklist: list[str]
    stakeholder_draft: str

    def to_dict(self) -> dict:
        return {
            "workflow_type": self.workflow_type,
            "summary": self.summary,
            "extracted_fields": self.extracted_fields,
            "risk_flags": self.risk_flags,
            "action_checklist": self.action_checklist,
            "stakeholder_draft": self.stakeholder_draft,
        }


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(DB_PATH)


def init_db() -> None:
    with connect() as con:
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS tickets (
                ticket_id TEXT PRIMARY KEY,
                created_date TEXT,
                closed_date TEXT,
                complaint_type TEXT,
                descriptor TEXT,
                borough TEXT,
                status TEXT,
                resolution_description TEXT,
                response_hours REAL
            )
            """
        )


def parse_dt(value: str) -> datetime | None:
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(value, fmt)
        except (TypeError, ValueError):
            pass
    return None


def response_hours(created: str, closed: str) -> float | None:
    start = parse_dt(created)
    end = parse_dt(closed)
    if not start or not end:
        return None
    return round((end - start).total_seconds() / 3600, 2)


def load_csv(path: Path = SAMPLE_CSV) -> int:
    init_db()
    count = 0
    with path.open(newline="", encoding="utf-8") as f, connect() as con:
        reader = csv.DictReader(f)
        for row in reader:
            hours = response_hours(row.get("created_date", ""), row.get("closed_date", ""))
            con.execute(
                """
                INSERT OR REPLACE INTO tickets
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row.get("ticket_id"),
                    row.get("created_date"),
                    row.get("closed_date"),
                    row.get("complaint_type"),
                    row.get("descriptor"),
                    row.get("borough"),
                    row.get("status"),
                    row.get("resolution_description"),
                    hours,
                ),
            )
            count += 1
    return count


def all_tickets(limit: int = 5000) -> list[dict]:
    init_db()
    with connect() as con:
        con.row_factory = sqlite3.Row
        rows = con.execute("SELECT * FROM tickets ORDER BY created_date DESC LIMIT ?", (limit,)).fetchall()
    return [dict(row) for row in rows]


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def classify_category(text: str) -> str:
    t = text.lower()
    scores = {}
    for category, terms in CATEGORY_RULES.items():
        scores[category] = sum(1 for term in terms if term in t)
    best, score = max(scores.items(), key=lambda item: item[1])
    return best if score > 0 else "General"


def detect_urgency(text: str, category: str) -> str:
    t = text.lower()
    emergency_score = sum(1 for term in EMERGENCY_TERMS if term in t)
    if category in {"Elevator", "Safety"} and emergency_score:
        return "emergency"
    if emergency_score >= 2:
        return "emergency"
    if emergency_score == 1 or category in {"Heat/Hot Water", "Plumbing", "Electrical", "Door/Lock"}:
        return "high"
    if category in {"Mold", "Pests", "Appliance"}:
        return "medium"
    return "low"


def missing_info(text: str) -> list[str]:
    t = text.lower()
    missing = []
    if not re.search(r"\b(unit|apt|apartment|room|floor)\b", t):
        missing.append("unit or floor number")
    if not re.search(r"\b(today|yesterday|since|hour|day|week|morning|night)\b", t):
        missing.append("when the issue started")
    if not re.search(r"\b(photo|video|picture|visible|smell|sound|noise)\b", t):
        missing.append("supporting evidence or symptom details")
    return missing


def ticket_text(ticket: dict) -> str:
    return " ".join(
        str(ticket.get(key, "") or "")
        for key in ("complaint_type", "descriptor", "borough", "resolution_description")
    )


def similar_cases(query: str, top_k: int = 3) -> list[dict]:
    tickets = all_tickets()
    if not tickets:
        return []
    docs = [ticket_text(ticket) for ticket in tickets]
    query_tokens = tokenize(query)
    doc_tokens = [tokenize(doc) for doc in docs]
    df = Counter(token for tokens in doc_tokens for token in set(tokens))
    n_docs = len(docs)

    def vector(tokens: Iterable[str]) -> Counter:
        tf = Counter(tokens)
        weights = Counter()
        for token, count in tf.items():
            idf = math.log((1 + n_docs) / (1 + df.get(token, 0))) + 1
            weights[token] = count * idf
        return weights

    qv = vector(query_tokens)
    results = []
    for ticket, tokens in zip(tickets, doc_tokens):
        dv = vector(tokens)
        dot = sum(qv[t] * dv[t] for t in qv)
        qnorm = math.sqrt(sum(v * v for v in qv.values()))
        dnorm = math.sqrt(sum(v * v for v in dv.values()))
        score = dot / (qnorm * dnorm) if qnorm and dnorm else 0
        if score > 0:
            results.append((score, ticket))
    results.sort(reverse=True, key=lambda item: item[0])
    return [
        {
            "ticket_id": ticket["ticket_id"],
            "complaint_type": ticket["complaint_type"],
            "descriptor": ticket["descriptor"],
            "resolution_description": ticket["resolution_description"],
            "similarity": round(score, 3),
        }
        for score, ticket in results[:top_k]
    ]


def build_checklist(category: str, urgency: str, missing: list[str]) -> list[str]:
    checklist = [
        "Confirm tenant contact details and access window.",
        "Record issue location, photos, and safety risks in the ticket.",
    ]
    if urgency in {"high", "emergency"}:
        checklist.append("Escalate to duty manager and dispatch responsible team immediately.")
    if category == "Heat/Hot Water":
        checklist += ["Check boiler status, water temperature, and affected units.", "Confirm restoration with tenant after repair."]
    elif category == "Plumbing":
        checklist += ["Inspect source of leak and isolate water if active.", "Check adjacent units for secondary damage."]
    elif category == "Electrical":
        checklist += ["Turn off affected circuit if sparking or overheating is reported.", "Assign licensed electrician for inspection."]
    elif category == "Pests":
        checklist += ["Schedule pest-control visit and inspect entry points.", "Log sanitation or sealing follow-up tasks."]
    elif category == "Elevator":
        checklist += ["Contact elevator contractor and confirm passenger safety.", "Post temporary service notice if elevator is unavailable."]
    elif category == "Safety":
        checklist += ["Perform immediate safety inspection.", "Document corrective action and notify building management."]
    if missing:
        checklist.append("Request missing information: " + ", ".join(missing) + ".")
    return checklist


def draft_tenant_reply(category: str, urgency: str, team: str, missing: list[str]) -> str:
    priority_note = "We have marked this as urgent and will escalate it to the responsible team." if urgency in {"high", "emergency"} else "We have logged the request and will arrange the appropriate follow-up."
    missing_note = ""
    if missing:
        missing_note = " To help us handle this faster, please provide: " + ", ".join(missing) + "."
    return (
        f"Thank you for reporting this {category.lower()} issue. {priority_note} "
        f"Our {team} will review the case and arrange the next action as soon as possible."
        f"{missing_note}"
    )


def triage(text: str) -> TriageResult:
    category = classify_category(text)
    urgency = detect_urgency(text, category)
    team = TEAM_MAP.get(category, TEAM_MAP["General"])
    missing = missing_info(text)
    cases = similar_cases(text)
    suggested = (
        "Dispatch immediately and notify building management."
        if urgency == "emergency"
        else "Create work order and schedule responsible team follow-up."
        if urgency == "high"
        else "Queue for standard maintenance review."
    )
    checklist = build_checklist(category, urgency, missing)
    reply = draft_tenant_reply(category, urgency, team, missing)
    return TriageResult(category, urgency, team, missing, suggested, checklist, reply, cases)


def dashboard_metrics() -> dict:
    tickets = all_tickets()
    by_category = Counter(t["complaint_type"] for t in tickets)
    by_borough = Counter(t["borough"] for t in tickets)
    hours = [t["response_hours"] for t in tickets if t.get("response_hours") is not None]
    avg_hours = round(sum(hours) / len(hours), 2) if hours else None
    return {
        "total_tickets": len(tickets),
        "avg_response_hours": avg_hours,
        "by_category": by_category.most_common(),
        "by_borough": by_borough.most_common(),
        "recent_tickets": tickets[:8],
    }


def split_sentences(text: str) -> list[str]:
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    return [s.strip() for s in sentences if len(s.strip()) > 20]


def keyword_sentences(text: str, keywords: list[str], limit: int = 3) -> list[str]:
    sentences = split_sentences(text)
    scored = []
    for sent in sentences:
        lower = sent.lower()
        score = sum(1 for kw in keywords if kw.lower() in lower)
        if score:
            scored.append((score, len(sent), sent))
    scored.sort(reverse=True)
    return [sent for _, _, sent in scored[:limit]]


def summarize_text(text: str, keywords: list[str]) -> str:
    picks = keyword_sentences(text, keywords, limit=3)
    if not picks:
        picks = split_sentences(text)[:3]
    return " ".join(picks) if picks else "No summary could be generated from the provided text."


def extract_money_values(text: str) -> list[str]:
    pattern = r"(?:HKD|USD|RMB|\$)\s?[\d,.]+(?:\s?(?:million|billion|m|bn))?"
    return re.findall(pattern, text, flags=re.IGNORECASE)


def extract_percentages(text: str) -> list[str]:
    return re.findall(r"\b\d+(?:\.\d+)?\s?%", text)


def extract_dates(text: str) -> list[str]:
    month = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*"
    patterns = [
        rf"\b{month}\s+\d{{1,2}},?\s+\d{{4}}\b",
        r"\b\d{4}-\d{1,2}-\d{1,2}\b",
        r"\b\d{1,2}/\d{1,2}/\d{2,4}\b",
        r"\bFY\d{4}\b",
        r"\b20\d{2}\b",
    ]
    found = []
    for pattern in patterns:
        found.extend(re.findall(pattern, text, flags=re.IGNORECASE))
    return list(dict.fromkeys(found))[:8]


def investment_research_workflow(text: str) -> DocumentWorkflowResult:
    keywords = ["revenue", "growth", "margin", "risk", "market", "customer", "debt", "cash", "investment", "valuation"]
    summary = summarize_text(text, keywords)
    risk_terms = ["risk", "decline", "loss", "debt", "litigation", "competition", "regulation", "slowdown", "uncertain"]
    risks = keyword_sentences(text, risk_terms, limit=5)
    fields = {
        "money_values": extract_money_values(text),
        "percentages": extract_percentages(text),
        "dates_or_periods": extract_dates(text),
        "detected_topics": [kw for kw in keywords if kw in text.lower()],
    }
    checklist = [
        "Validate source document date, issuer, and reporting period.",
        "Extract revenue, growth, margin, cash, debt, and valuation signals.",
        "Separate business fundamentals from temporary market sentiment.",
        "Flag material risks for analyst review.",
        "Prepare a one-page investment memo with recommendation, assumptions, and open questions.",
    ]
    draft = (
        "Preliminary investment note: the document has been reviewed for growth, financial, market, "
        "and risk signals. Please verify extracted figures against the source file before using this "
        "summary in an investment memo."
    )
    return DocumentWorkflowResult("investment_research", summary, fields, risks, checklist, draft)


def compliance_review_workflow(text: str) -> DocumentWorkflowResult:
    keywords = ["shall", "must", "required", "deadline", "terminate", "liability", "confidential", "privacy", "audit", "approval"]
    summary = summarize_text(text, keywords)
    risk_terms = ["penalty", "liability", "breach", "terminate", "indemnify", "without notice", "non-compliance", "confidential"]
    risks = keyword_sentences(text, risk_terms, limit=5)
    fields = {
        "dates_or_deadlines": extract_dates(text),
        "money_values": extract_money_values(text),
        "obligation_keywords": [kw for kw in keywords if kw in text.lower()],
        "approval_mentions": len(re.findall(r"\bapproval|approve|consent\b", text, flags=re.IGNORECASE)),
    }
    checklist = [
        "Confirm parties, effective date, renewal period, and termination rights.",
        "Extract obligations using shall/must/required language.",
        "Flag liability, indemnity, confidentiality, privacy, and audit clauses.",
        "Identify missing approval owners and escalation path.",
        "Generate a red/yellow/green review note for legal or compliance sign-off.",
    ]
    draft = (
        "Compliance review note: key obligations, deadlines, monetary terms, and risk clauses have "
        "been extracted for reviewer validation. Items flagged here should be checked against the "
        "original document before approval."
    )
    return DocumentWorkflowResult("compliance_review", summary, fields, risks, checklist, draft)
