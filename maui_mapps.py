"""Collect verified principal dwellings, apartment buildings and office buildings from Maui MAPPS."""

from datetime import date
import json
from pathlib import Path
import subprocess
from uuid import UUID


SOURCE = "https://mapps2.co.maui.hi.us/EnerGov_Prod/SelfService"


def read_maui_mapps(config, start, end):
    if config["source_url"] != SOURCE + "#/search":
        raise ValueError("Unexpected Maui County permit source URL")
    try:
        session = subprocess.run(
            ["node", str(Path(__file__).with_suffix(".cjs")), start.isoformat(), end.isoformat()],
            check=False, capture_output=True, encoding="utf-8", timeout=300,
        )
    except subprocess.TimeoutExpired as error:
        raise RuntimeError("Maui public permit collection exceeded 300 seconds") from error
    if session.returncode:
        reason = session.stderr.strip().splitlines()
        raise RuntimeError(reason[-1][:200] if reason else "Maui public permit collection failed")

    snapshot = json.loads(session.stdout)
    count, candidates, records = snapshot["count"], snapshot["candidates"], snapshot["records"]
    if type(count) is not int or type(candidates) is not int or not isinstance(records, list) or not len(records) <= candidates <= count:
        raise RuntimeError("Maui public permit check did not reconcile")
    permits = []
    for record in records:
        issue = date.fromisoformat(record["IssueDate"])
        if not start <= issue <= end:
            raise RuntimeError("Maui permit issue falls outside the search window")
        identity = UUID(record["CaseId"])
        permits.append((record, f"{SOURCE}#/permit/{identity}"))
    return permits
