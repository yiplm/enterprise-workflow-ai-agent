# Property Maintenance AI Agent - Project Start

## 1. Project Positioning

Build an LLM-powered property maintenance workflow assistant for property managers.

The project should look like a practical Forward-Deployed AI Builder project rather than a pure ML experiment. It should demonstrate that you can turn messy operational requests into a working AI tool with classification, retrieval, structured outputs, dashboards, and API-ready architecture.

## 2. Target Resume Story

> Built an LLM-powered property maintenance workflow agent that classifies tenant/311-style maintenance requests, assigns urgency, retrieves relevant SOP guidance, generates technician checklists and tenant replies, and visualizes operational trends through a dashboard.

Core JD alignment:

- Business workflow automation
- LLM / agentic workflow
- Data pipeline and dashboard
- API-ready tool
- Ambiguous operational problem solving
- Property-management relevance

## 3. Recommended Public Data

### Primary dataset: NYC 311 Service Requests

Use this as the main source of realistic service-request tickets.

Useful fields:

- `created_date`
- `closed_date`
- `agency`
- `complaint_type`
- `descriptor`
- `incident_zip`
- `borough`
- `status`
- `resolution_description`
- `latitude`, `longitude`

How we use it:

- Filter housing/building/property-related complaint types.
- Treat `complaint_type` and `descriptor` as ticket categories.
- Use `resolution_description` as historical guidance for RAG-style retrieval.
- Derive response time from `created_date` and `closed_date`.
- Build dashboard metrics by complaint type, borough, status, and response time.

### Secondary dataset: NYC HPD Housing Maintenance Code Complaints

Use this if we want more property-specific maintenance categories.

How we use it:

- Map complaint/problem types into operational categories such as heat/hot water, plumbing, pests, mold, elevator, electrical, fire safety, and structural issues.
- Use violation/problem descriptions to enrich the knowledge base.

### Optional dataset: Building Energy / HVAC anomaly data

Use later if we want to connect this project with your existing Building Energy Anomaly Detection project.

How we use it:

- Add a "predictive maintenance" module for HVAC anomalies.
- Show a stronger bridge to property operations and facility management.

## 4. MVP Scope

Build these features first:

1. Ticket intake
   - User enters a tenant complaint or selects a sample 311/HPD ticket.
   - Input fields: building, unit, description, optional category, optional urgency hint.

2. LLM classification
   - Output structured JSON:
     - category
     - urgency: low / medium / high / emergency
     - responsible team
     - missing information
     - suggested next action

3. RAG-style retrieval
   - Retrieve similar historical requests and resolution descriptions.
   - Use them to generate grounded response suggestions.

4. Technician checklist
   - Generate a concise action checklist.
   - Include safety checks and required follow-up information.

5. Tenant reply draft
   - Generate a polite response in English.
   - Optional bilingual version later: English + Chinese.

6. Operations dashboard
   - Ticket volume by category
   - Average response time
   - Emergency share
   - Most common unresolved categories
   - Recent high-priority tickets

## 5. Technical Stack

Recommended:

- Python
- FastAPI for backend API
- SQLite first, PostgreSQL later if needed
- Streamlit for quick dashboard
- Pandas for data processing
- Chroma or FAISS for vector retrieval
- OpenAI or Claude API for LLM reasoning
- Pydantic for structured JSON output

Optional upgrade:

- Next.js / TypeScript frontend
- Docker
- MCP tool wrapper for database/search actions

## 6. Evaluation Metrics

We need measurable results for the resume:

- Classification accuracy on a manually labeled sample of 100-200 tickets
- JSON validity rate for structured LLM outputs
- Average response generation latency
- Retrieval relevance: top-3 similar ticket hit rate by category
- Dashboard refresh time

Resume-friendly target:

- Classified 5,000+ maintenance tickets into operational categories.
- Achieved 90%+ structured-output validity.
- Reduced manual triage steps from 5 fields to 1 natural-language request.
- Generated technician checklists and tenant replies in under 5 seconds.

## 7. First Build Plan

### Day 1

- Download or query 5,000-20,000 NYC 311 housing/building-related records.
- Clean fields and derive response time.
- Define category and urgency mapping rules.

### Day 2

- Build baseline rule-based classifier.
- Create 100-200 manually reviewed examples for evaluation.
- Build SQLite schema.

### Day 3

- Add LLM structured classification with Pydantic schema.
- Add fallback rules for missing LLM/API access.

### Day 4

- Add retrieval over historical resolution descriptions.
- Generate technician checklist and tenant reply draft.

### Day 5

- Build Streamlit dashboard.
- Add screenshots, README, architecture diagram, and resume bullets.

## 8. Final Deliverables

- Working demo app
- Clean GitHub-style README
- Architecture diagram
- Data processing notebook/script
- API endpoints
- Dashboard screenshots
- Resume bullet points
- 300-word interview story

