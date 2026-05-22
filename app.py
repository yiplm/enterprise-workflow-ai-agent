from __future__ import annotations

import html
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from agent_core import (
    dashboard_metrics,
    investment_research_workflow,
    load_csv,
    SAMPLE_CSV,
    compliance_review_workflow,
    triage,
)


HOST = "127.0.0.1"
PORT = 8765


def page_shell(body: str) -> bytes:
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Enterprise Workflow AI Agent</title>
  <style>
    :root {{
      --ink: #172033;
      --muted: #627089;
      --line: #dbe3ef;
      --fill: #f6f8fb;
      --accent: #2266cc;
      --accent-dark: #174a93;
      --warn: #9b5a00;
      --good: #146c43;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif;
      color: var(--ink);
      background: #ffffff;
    }}
    header {{
      border-bottom: 1px solid var(--line);
      padding: 22px 32px 18px;
    }}
    h1 {{ margin: 0 0 6px; font-size: 28px; letter-spacing: 0; }}
    h2 {{ margin: 28px 0 12px; font-size: 18px; }}
    p {{ line-height: 1.5; }}
    .sub {{ color: var(--muted); margin: 0; }}
    main {{ max-width: 1180px; margin: 0 auto; padding: 22px 28px 40px; }}
    .grid {{ display: grid; gap: 16px; }}
    .metrics {{ grid-template-columns: repeat(4, minmax(0, 1fr)); }}
    .two {{ grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }}
    .card {{
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 16px;
      background: #fff;
    }}
    .metric-value {{ font-size: 28px; font-weight: 700; color: var(--accent-dark); }}
    .metric-label {{ color: var(--muted); font-size: 13px; margin-top: 4px; }}
    textarea {{
      width: 100%;
      min-height: 118px;
      padding: 12px;
      border: 1px solid var(--line);
      border-radius: 6px;
      font: inherit;
      resize: vertical;
    }}
    button {{
      margin-top: 10px;
      border: 0;
      border-radius: 6px;
      padding: 10px 14px;
      background: var(--accent);
      color: #fff;
      font-weight: 650;
      cursor: pointer;
    }}
    button:hover {{ background: var(--accent-dark); }}
    table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
    th, td {{ border-bottom: 1px solid var(--line); padding: 9px 8px; text-align: left; vertical-align: top; }}
    th {{ color: var(--muted); font-weight: 650; background: var(--fill); }}
    .pill {{ display: inline-block; padding: 3px 8px; border-radius: 999px; background: var(--fill); border: 1px solid var(--line); font-size: 12px; }}
    .high, .emergency {{ color: #8a1f11; font-weight: 700; }}
    .medium {{ color: var(--warn); font-weight: 700; }}
    .low {{ color: var(--good); font-weight: 700; }}
    ul {{ padding-left: 22px; }}
    @media (max-width: 840px) {{
      header {{ padding: 18px; }}
      main {{ padding: 18px; }}
      .metrics, .two {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <header>
    <h1>Enterprise Workflow AI Agent</h1>
    <p class="sub">Service operations copilot: triage, retrieval, checklist generation, tenant reply drafting, and dashboarding.</p>
  </header>
  <main>{body}</main>
</body>
</html>""".encode("utf-8")


def render_dashboard(result=None, query_text: str = "") -> bytes:
    metrics = dashboard_metrics()
    categories = "".join(
        f"<tr><td>{html.escape(str(k))}</td><td>{v}</td></tr>" for k, v in metrics["by_category"][:8]
    )
    boroughs = "".join(
        f"<tr><td>{html.escape(str(k))}</td><td>{v}</td></tr>" for k, v in metrics["by_borough"][:8]
    )
    recent = "".join(
        "<tr>"
        f"<td>{html.escape(str(t['ticket_id']))}</td>"
        f"<td>{html.escape(str(t['complaint_type']))}</td>"
        f"<td>{html.escape(str(t['descriptor']))}</td>"
        f"<td>{html.escape(str(t['borough']))}</td>"
        f"<td>{html.escape(str(t['response_hours']))}</td>"
        "</tr>"
        for t in metrics["recent_tickets"]
    )
    result_html = ""
    if result:
        cases = "".join(
            "<tr>"
            f"<td>{html.escape(c['ticket_id'])}</td>"
            f"<td>{html.escape(c['complaint_type'])}</td>"
            f"<td>{html.escape(c['descriptor'])}</td>"
            f"<td>{html.escape(c['resolution_description'])}</td>"
            f"<td>{c['similarity']}</td>"
            "</tr>"
            for c in result.similar_cases
        )
        checklist = "".join(f"<li>{html.escape(item)}</li>" for item in result.checklist)
        missing = ", ".join(result.missing_information) if result.missing_information else "None"
        result_html = f"""
        <section class="card">
          <h2>Triage Result</h2>
          <p><span class="pill">Category</span> {html.escape(result.category)}
          &nbsp; <span class="pill">Urgency</span> <span class="{result.urgency}">{html.escape(result.urgency)}</span>
          &nbsp; <span class="pill">Team</span> {html.escape(result.responsible_team)}</p>
          <p><strong>Suggested next action:</strong> {html.escape(result.suggested_next_action)}</p>
          <p><strong>Missing information:</strong> {html.escape(missing)}</p>
          <h2>Technician Checklist</h2>
          <ul>{checklist}</ul>
          <h2>Tenant Reply Draft</h2>
          <p>{html.escape(result.tenant_reply)}</p>
          <h2>Similar Historical Cases</h2>
          <table><thead><tr><th>ID</th><th>Type</th><th>Descriptor</th><th>Resolution</th><th>Score</th></tr></thead><tbody>{cases}</tbody></table>
        </section>
        """
    body = f"""
    <section class="grid metrics">
      <div class="card"><div class="metric-value">{metrics["total_tickets"]}</div><div class="metric-label">Tickets in database</div></div>
      <div class="card"><div class="metric-value">{metrics["avg_response_hours"]}</div><div class="metric-label">Average response hours</div></div>
      <div class="card"><div class="metric-value">{len(metrics["by_category"])}</div><div class="metric-label">Complaint categories</div></div>
      <div class="card"><div class="metric-value">3</div><div class="metric-label">Enterprise scenarios planned</div></div>
    </section>

    <section class="card">
      <h2>Ticket Intake</h2>
      <form method="post" action="/triage">
        <textarea name="text" placeholder="Example: Tenant reports no hot water in unit 12B since this morning. There is a baby in the apartment.">{html.escape(query_text)}</textarea>
        <button type="submit">Run Triage</button>
      </form>
    </section>

    {result_html}

    <section class="grid two">
      <div class="card">
        <h2>Ticket Volume by Category</h2>
        <table><thead><tr><th>Category</th><th>Count</th></tr></thead><tbody>{categories}</tbody></table>
      </div>
      <div class="card">
        <h2>Ticket Volume by Borough</h2>
        <table><thead><tr><th>Borough</th><th>Count</th></tr></thead><tbody>{boroughs}</tbody></table>
      </div>
    </section>

    <section class="card">
      <h2>Recent Tickets</h2>
      <table><thead><tr><th>ID</th><th>Type</th><th>Descriptor</th><th>Borough</th><th>Response Hours</th></tr></thead><tbody>{recent}</tbody></table>
    </section>
    """
    return page_shell(body)


def render_document_workflow(kind: str, result=None, text: str = "") -> bytes:
    if kind == "investment":
        title = "Investment Research Copilot"
        subtitle = "Paste annual-report, company, market, or fund notes to generate an analyst-ready first pass."
        action = "/investment"
        placeholder = "Paste company report text, market notes, or fund description..."
    else:
        title = "Compliance Review Copilot"
        subtitle = "Paste contract, policy, or procedure text to extract obligations, risk flags, and review checklist."
        action = "/compliance"
        placeholder = "Paste contract or compliance policy text..."

    result_html = ""
    if result:
        fields = "".join(
            f"<tr><td>{html.escape(str(k))}</td><td>{html.escape(json.dumps(v, ensure_ascii=False))}</td></tr>"
            for k, v in result.extracted_fields.items()
        )
        risks = "".join(f"<li>{html.escape(item)}</li>" for item in result.risk_flags) or "<li>No obvious risk flags found in this short sample.</li>"
        checklist = "".join(f"<li>{html.escape(item)}</li>" for item in result.action_checklist)
        result_html = f"""
        <section class="card">
          <h2>Workflow Output</h2>
          <p><span class="pill">Workflow</span> {html.escape(result.workflow_type)}</p>
          <h2>Executive Summary</h2>
          <p>{html.escape(result.summary)}</p>
          <h2>Extracted Fields</h2>
          <table><thead><tr><th>Field</th><th>Value</th></tr></thead><tbody>{fields}</tbody></table>
          <h2>Risk Flags</h2>
          <ul>{risks}</ul>
          <h2>Action Checklist</h2>
          <ul>{checklist}</ul>
          <h2>Stakeholder Draft</h2>
          <p>{html.escape(result.stakeholder_draft)}</p>
        </section>
        """

    body = f"""
    <section class="card">
      <p><a href="/">Service Operations</a> · <a href="/investment">Investment Research</a> · <a href="/compliance">Compliance Review</a></p>
      <h2>{title}</h2>
      <p>{subtitle}</p>
      <form method="post" action="{action}">
        <textarea name="text" placeholder="{html.escape(placeholder)}">{html.escape(text)}</textarea>
        <button type="submit">Run Workflow</button>
      </form>
    </section>
    {result_html}
    """
    return page_shell(body)


class Handler(BaseHTTPRequestHandler):
    def _send(self, data: bytes, content_type: str = "text/html; charset=utf-8") -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/triage":
            text = parse_qs(parsed.query).get("text", [""])[0]
            result = triage(text)
            data = json.dumps(result.to_dict(), indent=2).encode("utf-8")
            self._send(data, "application/json; charset=utf-8")
            return
        if parsed.path == "/api/investment":
            text = parse_qs(parsed.query).get("text", [""])[0]
            data = json.dumps(investment_research_workflow(text).to_dict(), indent=2).encode("utf-8")
            self._send(data, "application/json; charset=utf-8")
            return
        if parsed.path == "/api/compliance":
            text = parse_qs(parsed.query).get("text", [""])[0]
            data = json.dumps(compliance_review_workflow(text).to_dict(), indent=2).encode("utf-8")
            self._send(data, "application/json; charset=utf-8")
            return
        if parsed.path == "/investment":
            self._send(render_document_workflow("investment"))
            return
        if parsed.path == "/compliance":
            self._send(render_document_workflow("compliance"))
            return
        self._send(render_dashboard())

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8")
        text = parse_qs(raw).get("text", [""])[0]
        if self.path == "/triage":
            self._send(render_dashboard(triage(text), text))
            return
        if self.path == "/investment":
            self._send(render_document_workflow("investment", investment_research_workflow(text), text))
            return
        if self.path == "/compliance":
            self._send(render_document_workflow("compliance", compliance_review_workflow(text), text))
            return
        self.send_error(404)


def main() -> None:
    if not Path("data/tickets.db").exists():
        load_csv(SAMPLE_CSV)
    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    server = ThreadingHTTPServer((HOST, port), Handler)
    print(f"Serving Enterprise Workflow AI Agent at http://{HOST}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
