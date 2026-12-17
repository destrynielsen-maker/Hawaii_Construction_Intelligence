"""Hawaiʻi County public issued new-building search."""

from datetime import datetime
import json
from pathlib import Path
import re
import subprocess
from uuid import UUID


SOURCE = "https://hawaiicountyhi-energovpub.tylerhost.net/Apps/SelfService"
PERMIT_NUMBER = re.compile(r"[A-Z0-9][A-Z0-9.-]{3,47}", re.ASCII)
ISSUE_DATE = re.compile(r"\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}(?:\.0+)?)?", re.ASCII)
NEW_BUILDING_SCOPES = {
    ("Residential New Construction", "Residential New Construction"),
    ("Non-Residential New Construction", "Non-Residential New Construction"),
}
ISSUANCE_STATUSES = {"Issued", "Completed", "Finaled"}


def browser_snapshot(start, end):
    script = Path(__file__).with_suffix(".cjs")
    try:
        session = subprocess.run(
            ["node", str(script), start.isoformat(), end.isoformat()],
            check=False, capture_output=True, encoding="utf-8", timeout=150,
        )
    except subprocess.TimeoutExpired as error:
        raise RuntimeError("Hawaiʻi County guest permit search exceeded 150 seconds") from error
    if session.returncode:
        reason = session.stderr.strip().splitlines()
        raise RuntimeError(reason[-1][:240] if reason else "Hawaiʻi County guest permit search failed")
    return json.loads(session.stdout)


def permit_rows(snapshot, start, end):
    records = snapshot.get("records")
    count = snapshot.get("count")
    if type(count) is not int or count < 0 or not isinstance(records, list) or count != len(records):
        raise RuntimeError("Hawaiʻi County permit count did not reconcile")

    numbers, case_ids = set(), set()
    collected = []
    for row in records:
        if not isinstance(row, dict) or type(row.get("ModuleName")) is not int or row["ModuleName"] != 2:
            raise RuntimeError("Hawaiʻi County permit search returned a non-permit row")
        number = row.get("CaseNumber")
        if not isinstance(number, str) or not PERMIT_NUMBER.fullmatch(number):
            raise RuntimeError("Hawaiʻi County permit identity is invalid")
        issued = row.get("IssueDate")
        if not isinstance(issued, str) or not ISSUE_DATE.fullmatch(issued):
            raise RuntimeError("Official Hawaiʻi County issue date is missing or malformed")
        civil_day = datetime.fromisoformat(issued).date()
        if not start <= civil_day <= end:
            raise RuntimeError("Hawaiʻi County permit issue date fell outside the requested interval")
        case_id = str(UUID(row.get("CaseId") or ""))
        if number in numbers or case_id in case_ids:
            raise RuntimeError("Hawaiʻi County permit search returned duplicate identities")
        numbers.add(number)
        case_ids.add(case_id)
        scope = row.get("CaseType"), row.get("CaseWorkclass")
        if scope not in NEW_BUILDING_SCOPES or row.get("CaseStatus") not in ISSUANCE_STATUSES:
            continue
        summary = row.get("ScopeSummary")
        home = summary in ("New single-family dwelling", "New single-family dwelling. Work started.")
        school = summary == "New classroom building for Ernest Bowen De Silva Elementary School"
        if summary is not None and not (home or school):
            raise RuntimeError("Unsupported EPIC scope summary")
        if school and row["CaseType"] != "Non-Residential New Construction":
            raise RuntimeError("EPIC school scope conflicts with permit type")
        if home and row["CaseType"] != "Residential New Construction":
            raise RuntimeError("EPIC dwelling scope conflicts with permit type")
        units = row.get("StatedUnits")
        if units is not None and (not home or type(units) is not int or units != 1):
            raise RuntimeError("EPIC dwelling units conflict with verified scope")
        official_row = dict(row, IssueDate=civil_day.isoformat(),
                            BuildingScope="Single-family dwelling" if home else row["CaseType"],
                            ScopeSummary=summary, StatedUnits=units,
                            WorksiteAddress=row.get("WorksiteAddress"),
                            WorksiteCity=row.get("WorksiteCity"),
                            SourceProjectName=row.get("ProjectName") or row.get("CaseName"))
        collected.append((official_row, f"{SOURCE}#/permit/{case_id}"))
    return collected


def read_hawaii_epic(config, start, end):
    if config["source_url"] != SOURCE + "#/search":
        raise ValueError("Unexpected Hawaiʻi County permit source URL")
    return permit_rows(browser_snapshot(start, end), start, end)
