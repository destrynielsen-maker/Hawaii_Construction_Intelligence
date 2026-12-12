"""Publish reviewed Kauaʻi planning observations from County meeting records."""

from datetime import date, datetime
from html import escape
import re
from urllib.parse import urlsplit


ISSUER = "Kauaʻi County"
INDEX = "https://www.kauai.gov/Government/Boards-and-Commissions/Planning-Commission"
EXPORT = "kauai-planning"
FIELDS = ("key", "case_key", "record_kind", "issuer", "case_id", "event_date", "milestone",
          "evidence_edition", "project_name", "location", "proposed_lots", "summary", "official_evidence_url")
STAGES = {
    "agenda": {"agenda_listing": "Listed for commission consideration"},
    "approved minutes": {
        "extension_motion": "Subdivision Committee passed extension motion",
        "final_map_motion": "Subdivision Committee passed final-map motion",
    },
    "draft minutes": {"final_map_motion": "Subdivision Committee final-map motion reported in draft minutes"},
}
CASE_PATTERN = re.compile(r"(?:S|PDU|SMA\(U\))-[0-9]{4}-[0-9]+")


def verified_snapshot(intake):
    reviewed = datetime.fromisoformat(intake["reviewed_at"])
    if intake["issuer"] != ISSUER or reviewed.tzinfo is None:
        raise ValueError("Official Kauaʻi issuer and dated review required")
    reports = {}
    observations = {}
    for report in intake["reports"]:
        day = date.fromisoformat(report["meeting_date"])
        edition = report["edition"]
        url = urlsplit(report["url"])
        if (
            day > reviewed.date() or edition not in STAGES or url.scheme != "https"
            or url.netloc != "www.kauai.gov" or not url.path.startswith("/files/assets/public/")
            or not url.path.endswith(".pdf") or url.query or url.fragment
            or not re.fullmatch(r"[0-9a-f]{64}", report["sha256"])
        ):
            raise ValueError("Invalid reviewed Kauaʻi County meeting document")
        report_key = (day, edition)
        if report_key in reports:
            if reports[report_key] != report:
                raise ValueError(f"Conflicting reviewed Kauaʻi meeting documents: {report_key}")
            continue
        reports[report_key] = report
        for case in report["cases"]:
            case_id = case["case_id"]
            stage = case["stage"]
            page = case["pdf_page"]
            lots = case.get("proposed_lots")
            if (
                not CASE_PATTERN.fullmatch(case_id) or stage not in STAGES[edition] or type(page) is not int or page < 1
                or any(not case[field].strip() for field in ("project_name", "location", "summary"))
                or (lots is not None and (type(lots) is not int or lots < 1))
            ):
                raise ValueError(f"Invalid Kauaʻi County planning case: {case_id}")
            case_key = f"HI:KAUAI COUNTY:PLANNING:{case_id}"
            key = f"{case_key}:{day}:{stage}"
            if key in observations:
                raise ValueError(f"Duplicate Kauaʻi County planning observation: {key}")
            observations[key] = dict(
                key=key, case_key=case_key, record_kind="planning", issuer=ISSUER, case_id=case_id,
                event_date=day.isoformat(), milestone=STAGES[edition][stage], evidence_edition=edition,
                project_name=case["project_name"], location=case["location"], proposed_lots=lots,
                summary=case["summary"], official_evidence_url=f"{report['url']}#page={page}",
            )
    if not reports:
        raise ValueError("No reviewed Kauaʻi County meeting documents")
    rows = sorted(observations.values(), key=lambda row: (row["event_date"], row["key"]), reverse=True)
    return dict(
        schema_version=1, issuer=ISSUER, record_kind="planning", source_url=INDEX, reviewed_at=reviewed.isoformat(),
        scope="Selected housing and mixed-use docket entries and subdivision motions in reviewed County meeting records.",
        source_health=dict(
            status="manual", reviewed_at=reviewed.isoformat(), latest_official_record_date=max(day for day, _ in reports).isoformat(),
            case_count=len({row["case_key"] for row in rows}), observation_count=len(rows),
        ),
        reviewed_documents=[dict(meeting_date=day.isoformat(), edition=edition,
                                 url=report["url"], sha256=report["sha256"])
                            for (day, edition), report in sorted(reports.items())],
        observations=rows,
    )


def render_reader(snapshot):
    columns = (("case_id", "Case"), ("event_date", "Meeting date"), ("milestone", "Planning milestone"),
               ("project_name", "Project"), ("location", "Location"), ("proposed_lots", "Proposed lots"), ("summary", "Scope"))
    rows = []
    for row in snapshot["observations"]:
        cells = "".join(f'<td data-label="{label}">{escape(str(row[field] if row[field] is not None else ""))}</td>'
                        for field, label in columns)
        rows.append(f'<tr>{cells}<td><a href="{escape(row["official_evidence_url"])}">County {row["evidence_edition"]}</a></td></tr>')
    headers = "".join(f"<th>{label}</th>" for _, label in columns)
    checked = escape(snapshot["reviewed_at"][:10])
    latest = escape(snapshot["source_health"]["latest_official_record_date"])
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>Kauaʻi County planning activity</title>'
        '<style>body{max-width:76rem;margin:1rem auto;padding:0 1rem;font:1rem/1.5 system-ui;color-scheme:light dark}'
        'table{width:100%;border-collapse:collapse;overflow-wrap:anywhere}th,td{text-align:left;padding:.5rem;border-bottom:1px solid GrayText}'
        '@media(max-width:52rem){table,tbody,tr,td{display:block}'
        'thead{position:absolute;clip-path:inset(50%);width:1px;height:1px;overflow:hidden}'
        'td{border:0;padding:.16rem 0}td[data-label]::before{content:attr(data-label) " · ";font-weight:bold}'
        'tr{border-top:1px solid GrayText;padding:.5rem 0}}</style>'
        '<h1>Kauaʻi County planning activity</h1>'
        f'<p>Manually reviewed {checked}. Latest reviewed meeting {latest}. {escape(snapshot["scope"])}</p>'
        '<p>Meeting dates describe planning actions. Lot counts are proposals. Draft minutes are labeled on the observations they support.</p>'
        f'<p><a href="{EXPORT}.csv">CSV</a> · <a href="{EXPORT}.json">JSON and source health</a> · '
        f'<a href="{INDEX}">County meeting records</a></p>'
        f'<table><thead><tr>{headers}<th>Evidence</th></tr></thead><tbody>{"".join(rows)}</tbody></table></html>\n'
    )
