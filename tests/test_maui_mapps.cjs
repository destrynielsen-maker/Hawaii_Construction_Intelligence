const assert = require("node:assert/strict");
const { test } = require("node:test");
const { isMainDwellingCandidate, verifyScope, validateSearchRow } = require("../maui_mapps.cjs");

const permit = {
  ModuleName: 2,
  CaseNumber: "B2026-00001",
  CaseId: "12345678-0000-4000-8000-000000000001",
  CaseStatus: "Issued",
  CaseType: "Building Permit - New/Addition/Alteration",
  CaseWorkclass: "New/Addition/Alteration",
  IssueDate: "2026-12-03T00:00:00",
  Description: "PROJECT - MAIN DWELLING W/ ATTACHED GARAGE",
};

function details(work = "New", structure = "Single Family Dwellings", units = "1") {
  return ["Permit " + permit.CaseNumber, "Type:", permit.CaseType, "Status:", "Issued", "Issue Date:", "12/3/2026",
    "Description:", permit.Description, "Nature of Work", work, "General Structure Class", structure,
    "Number of new dwelling units with this application", units];
}

test("Maui requires the public card to affirm new principal dwelling scope", () => {
  assert.equal(isMainDwellingCandidate(permit), true);
  assert.equal(isMainDwellingCandidate({ ...permit, Description: "PROJECT - MAIN DWELLING ADD/ALT" }), false);
  assert.equal(isMainDwellingCandidate({ ...permit, Description: "PROJECT - ACCESSORY DWELLING" }), false);
  assert.equal(isMainDwellingCandidate({ ...permit, CaseStatus: "Applied" }), false);
  assert.equal(verifyScope(permit, details()), true);
  assert.equal(verifyScope(permit, details("Addition/Alteration/Repair")), false);
  assert.equal(verifyScope(permit, details("New", "Structures Other Than Buildings", "0")), false);
  assert.equal(verifyScope(permit, details("New", "Single Family Dwellings", "2")), false);
  assert.throws(() => verifyScope(permit, details().map((field) => field === "12/3/2026" ? "12/02/2026" : field)), /issue date/);
  assert.throws(() => verifyScope(permit, details().slice(0, 9)), /Nature of Work/);
});

test("Maui rejects duplicate identities and out-of-window records before classifying", () => {
  const identities = { numbers: new Set(), cases: new Set() };
  validateSearchRow({ ...permit, IssueDate: "2026-12-03T14:13:28" }, "2026-12-01", "2026-12-03", identities);
  assert.throws(() => validateSearchRow(permit, "2026-12-01", "2026-12-03", identities), /repeated identity/);
  assert.throws(() => validateSearchRow(permit, "2026-12-01", "2026-12-02", identities), /out-of-window/);
});
