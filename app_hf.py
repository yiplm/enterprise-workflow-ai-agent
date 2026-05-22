from __future__ import annotations

import json

import gradio as gr

from agent_core import (
    SAMPLE_CSV,
    compliance_review_workflow,
    investment_research_workflow,
    load_csv,
    triage,
)


load_csv(SAMPLE_CSV)


SERVICE_EXAMPLE = (
    "Tenant reports no hot water in unit 12B since this morning. "
    "There is a baby in the apartment and the tenant asks for urgent help."
)

INVESTMENT_EXAMPLE = (
    "Revenue grew 18% in FY2025, supported by higher occupancy and rental income. "
    "However, debt increased to USD 120 million and management noted margin risk, "
    "higher financing cost, and competition in the core market."
)

COMPLIANCE_EXAMPLE = (
    "The supplier shall maintain confidentiality for all tenant and transaction data. "
    "Approval is required before any data transfer to subcontractors. "
    "A penalty of HKD 500000 applies for breach. The agreement terminates on 2026-12-31."
)


def run_service(text: str) -> tuple[str, str, str, str]:
    result = triage(text)
    payload = result.to_dict()
    checklist = "\n".join(f"- {item}" for item in result.checklist)
    cases = "\n".join(
        f"- {case['ticket_id']} | {case['complaint_type']} | {case['descriptor']} | similarity={case['similarity']}"
        for case in result.similar_cases
    )
    summary = (
        f"Category: {result.category}\n"
        f"Urgency: {result.urgency}\n"
        f"Responsible team: {result.responsible_team}\n"
        f"Suggested action: {result.suggested_next_action}\n"
        f"Missing information: {', '.join(result.missing_information) if result.missing_information else 'None'}"
    )
    return summary, checklist, result.tenant_reply, cases or "No similar cases found."


def run_investment(text: str) -> tuple[str, str, str, str]:
    result = investment_research_workflow(text)
    fields = json.dumps(result.extracted_fields, indent=2, ensure_ascii=False)
    risks = "\n".join(f"- {item}" for item in result.risk_flags) or "No obvious risk flags found."
    checklist = "\n".join(f"- {item}" for item in result.action_checklist)
    return result.summary, fields, risks, checklist


def run_compliance(text: str) -> tuple[str, str, str, str]:
    result = compliance_review_workflow(text)
    fields = json.dumps(result.extracted_fields, indent=2, ensure_ascii=False)
    risks = "\n".join(f"- {item}" for item in result.risk_flags) or "No obvious risk flags found."
    checklist = "\n".join(f"- {item}" for item in result.action_checklist)
    return result.summary, fields, risks, checklist


with gr.Blocks(title="Enterprise Workflow AI Agent") as demo:
    gr.Markdown(
        """
        # Enterprise Workflow AI Agent

        Multi-scenario AI workflow automation MVP for service operations, investment research,
        and compliance review. This demo uses deterministic structured workflows so it can run
        without paid API keys; it is designed to be upgraded with LLM function calling and RAG.
        """
    )

    with gr.Tab("Service Operations"):
        service_input = gr.Textbox(
            label="Tenant or service request",
            value=SERVICE_EXAMPLE,
            lines=5,
        )
        service_btn = gr.Button("Run Service Triage")
        service_summary = gr.Textbox(label="Structured triage", lines=6)
        service_checklist = gr.Textbox(label="Technician checklist", lines=8)
        service_reply = gr.Textbox(label="Tenant reply draft", lines=5)
        service_cases = gr.Textbox(label="Similar historical cases", lines=5)
        service_btn.click(
            run_service,
            inputs=service_input,
            outputs=[service_summary, service_checklist, service_reply, service_cases],
        )

    with gr.Tab("Investment Research"):
        investment_input = gr.Textbox(
            label="Company, annual-report, market, or fund text",
            value=INVESTMENT_EXAMPLE,
            lines=7,
        )
        investment_btn = gr.Button("Run Investment Workflow")
        investment_summary = gr.Textbox(label="Executive summary", lines=5)
        investment_fields = gr.Code(label="Extracted fields", language="json")
        investment_risks = gr.Textbox(label="Risk flags", lines=6)
        investment_checklist = gr.Textbox(label="Analyst checklist", lines=6)
        investment_btn.click(
            run_investment,
            inputs=investment_input,
            outputs=[investment_summary, investment_fields, investment_risks, investment_checklist],
        )

    with gr.Tab("Compliance Review"):
        compliance_input = gr.Textbox(
            label="Contract, policy, or procedure text",
            value=COMPLIANCE_EXAMPLE,
            lines=7,
        )
        compliance_btn = gr.Button("Run Compliance Workflow")
        compliance_summary = gr.Textbox(label="Review summary", lines=5)
        compliance_fields = gr.Code(label="Extracted fields", language="json")
        compliance_risks = gr.Textbox(label="Risk flags", lines=6)
        compliance_checklist = gr.Textbox(label="Reviewer checklist", lines=6)
        compliance_btn.click(
            run_compliance,
            inputs=compliance_input,
            outputs=[compliance_summary, compliance_fields, compliance_risks, compliance_checklist],
        )

    gr.Markdown(
        """
        ## Upgrade path

        - Replace deterministic workflows with OpenAI/Claude structured outputs.
        - Add RAG over NYC 311, HPD, investment reports, and compliance policy documents.
        - Expose the workflows as FastAPI endpoints and MCP-compatible tools.
        """
    )


if __name__ == "__main__":
    demo.launch()
