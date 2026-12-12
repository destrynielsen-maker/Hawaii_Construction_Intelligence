"""Publish a dated, reviewed edition of Honolulu Council housing actions."""

from datetime import date, datetime, timezone
from html import escape
import re
from urllib.parse import urlsplit


ISSUER = "Honolulu County"
INDEX = "https://hnldoc.ehawaii.gov/hnldoc/browse/agendas"
CALENDAR = "https://www.honolulu.gov/clerk/clk-council-calendar/"
EXPORT = "honolulu-planning"
FIELDS = ("key", "case_key", "record_kind", "issuer", "case_id", "event_date", "milestone",
          "project_name", "location", "summary", "official_evidence_url")
STAGES = {
    "land_agreement_authorized": "Pre-development agreement and ground lease authorized",
    "development_exemptions_approved": "Development exemptions approved",
    "commencement_deadline_extended": "Construction commencement deadline extended",
}


def verified_snapshot(intake):
    reviewed = datetime.fromisoformat(intake["reviewed_at"])
    first = date.fromisoformat(intake["period_start"])
    latest = date.fromisoformat(intake["period_end"])
    if (intake["issuer"] != ISSUER or reviewed.tzinfo is None
            or reviewed > datetime.now(timezone.utc) or not first <= latest <= reviewed.date()):
        raise ValueError("Invalid Honolulu Council review dates or issuer")
    if not intake["next_edition"].strip():
        raise ValueError("Next Honolulu Council edition is required")

    observations = {}
    documents = {}
    for action in intake["actions"]:
        day = date.fromisoformat(action["event_date"])
        case_id = action["case_id"]
        stage = action["stage"]
        url = urlsplit(action["official_evidence_url"])
        digest = action["sha256"]
        if (
            not first <= day <= latest or stage not in STAGES or not re.fullmatch(r"RES\d{2}-\d+", case_id)
            or url.scheme != "https" or url.netloc != "hnldoc.ehawaii.gov"
            or url.path != "/hnldoc/document-download" or not re.fullmatch(r"id=\d+", url.query)
            or not re.fullmatch(r"page=[1-9]\d*", url.fragment) or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or any(not action[field].strip() for field in ("project_name", "location", "summary"))
        ):
            raise ValueError(f"Invalid Honolulu Council action for {case_id}")
        document = url._replace(fragment="").geturl()
        if documents.setdefault(document, digest) != digest:
            raise ValueError("Conflicting evidence for the same Honolulu Council document")
        case_key = f"HI:HONOLULU COUNTY:PLANNING:{case_id}"
        key = f"{case_key}:{day}:{stage}"
        if key in observations:
            raise ValueError("Duplicate Honolulu Council planning milestone")
        observations[key] = {
            **{field: action[field] for field in ("case_id", "event_date", "project_name", "location",
                                                   "summary", "official_evidence_url")},
            "key": key, "case_key": case_key, "record_kind": "planning", "issuer": ISSUER,
            "milestone": STAGES[stage],
        }
    if not observations:
        raise ValueError("No reviewed Honolulu Council actions")
    rows = sorted(observations.values(), key=lambda row: (row["event_date"], row["key"]), reverse=True)
    return {
        "schema_version": 1, "issuer": ISSUER, "record_kind": "planning", "source_url": INDEX,
        "reviewed_at": reviewed.isoformat(),
        "scope": "Selected adopted Honolulu City Council resolutions for affordable and workforce housing on Oʻahu.",
        "source_health": {
            "status": "manual", "collection_method": "Reviewed public Council adoption records",
            "reviewed_period_start": first.isoformat(), "reviewed_period_end": latest.isoformat(),
            "latest_official_record_date": rows[0]["event_date"], "next_edition": intake["next_edition"],
            "next_edition_url": CALENDAR,
            "case_count": len({row["case_key"] for row in rows}), "observation_count": len(rows),
        },
        "reviewed_documents": [{"url": url, "sha256": digest} for url, digest in sorted(documents.items())],
        "observations": rows,
    }


def render_reader(snapshot):
    health = snapshot["source_health"]
    items = []
    for row in snapshot["observations"]:
        items.append(f"""<article data-event-id="{escape(row['key'])}">
<h2>{escape(row['case_id'])} · {escape(row['project_name'])}</h2>
<p><time>{escape(row['event_date'])}</time> · {escape(row['milestone'])}</p>
<p>{escape(row['location'])}</p><p>{escape(row['summary'])}</p>
<p><a href="{escape(row['official_evidence_url'])}">Official Council evidence</a></p></article>""")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Honolulu housing planning</title>
<style>:root{{color-scheme:light dark}}body{{font:1rem/1.5 system-ui,sans-serif;margin:0}}
main{{max-width:58rem;margin:auto;padding:clamp(1rem,4vw,2rem)}}article{{padding:.75rem 0;border-top:1px solid}}
h2{{font-size:1.2rem}}a{{text-underline-offset:.2em}}</style></head>
<body><main><p><a href="../">Hawaiʻi dashboard</a></p><h1>Honolulu housing planning</h1>
<p>{escape(snapshot['scope'])} The building permit register is a separate source.</p>
<p>{health['case_count']} Council cases · {health['observation_count']} observed actions.
Reviewed meeting editions from <time>{health['reviewed_period_start']}</time> through <time>{health['reviewed_period_end']}</time>.</p>
<p>Next edition to review — {escape(health['next_edition'])} <a href="{CALENDAR}">Official calendar</a></p>
<p><a href="{EXPORT}.csv">CSV</a> · <a href="{EXPORT}.json">JSON and source health</a> · <a href="{INDEX}">Council records</a></p>
{''.join(items)}</main></body></html>"""
