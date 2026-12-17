const assert = require("node:assert/strict");
const { test } = require("node:test");
const { isBuildingCandidate, verifyScope, validateSearchRow } = require("../maui_mapps.cjs");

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

function details(work = "New", structure = "Single Family Dwellings", units = "1", description = permit.Description) {
  return ["Permit " + permit.CaseNumber, "Type:", permit.CaseType, "Status:", "Issued", "Issue Date:", "12/3/2026",
    "Description:", description, "Nature of Work", work, "General Structure Class", structure,
    "Number of new dwelling units with this application", units];
}

test("Maui requires the public card to affirm new principal dwelling scope", () => {
  assert.equal(isBuildingCandidate(permit), true);
  assert.equal(isBuildingCandidate({ ...permit, Description: "PROJECT - MAIN DWELLING ADD/ALT" }), false);
  assert.equal(isBuildingCandidate({ ...permit, Description: "PROJECT - ACCESSORY DWELLING" }), false);
  assert.equal(isBuildingCandidate({ ...permit, CaseStatus: "Applied" }), false);
  assert.deepEqual(verifyScope(permit, details()), {
    Classification: "SINGLE_FAMILY", ProjectName: "New main dwelling", Units: 1,
  });
  assert.equal(verifyScope(permit, details("Addition/Alteration/Repair")), null);
  assert.equal(verifyScope(permit, details("New", "Structures Other Than Buildings", "0")), null);
  assert.equal(verifyScope(permit, details("New", "Single Family Dwellings", "2")), null);
  assert.throws(() => verifyScope(permit, details().map((field) => field === "12/3/2026" ? "12/02/2026" : field)), /issue date/);
  assert.throws(() => verifyScope(permit, details().slice(0, 9)), /Nature of Work/);
});

test("Maui separates new single dwellings and farm dwellings from existing-parcel work or registrations", () => {
  const dwelling = { ...permit, Description: "HOUSING DEVELOPMENT - DWELLING" };
  const scopedDetails = (existing, work = "New") =>
    [...details(work, "Single Family Dwellings", "1", dwelling.Description),
      "Number of existing dwelling units on entire parcel", existing];
  assert.equal(isBuildingCandidate(dwelling), true);
  assert.deepEqual(verifyScope(dwelling, scopedDetails("0")), {
    Classification: "SINGLE_FAMILY", ProjectName: "New main dwelling", Units: 1,
  });
  assert.equal(verifyScope(dwelling, scopedDetails("1")), null);
  assert.equal(verifyScope(dwelling, scopedDetails("0", "Design Registration")), null);
  const farm = { ...permit, Description: "FARM - MAIN FARM DWELLING" };
  assert.equal(isBuildingCandidate(farm), true);
  assert.equal(verifyScope(farm, details("New", "Single Family Dwellings", "1", farm.Description)).Units, 1);
  assert.equal(isBuildingCandidate({ ...farm, Description: "FARM - FARM DWELLING ADD/ALT" }), false);
});

test("Maui requires an explicitly named new office building and corroborated occupancy class", () => {
  const office = { ...permit, Description: "PROJECT - MODULAR OFFICE BUILDING/DECK" };
  const card = (work, structure) => details(work, structure, "", office.Description).slice(0, -2);
  assert.equal(isBuildingCandidate(office), true);
  assert.deepEqual(verifyScope(office, card("New", "Office, Professional and Business")), {
    Classification: "COMMERCIAL", ProjectName: "New office building", Units: null,
  });
  assert.equal(verifyScope(office, card("Addition/Alteration/Repair", "Office, Professional and Business")), null);
  assert.equal(verifyScope({ ...office, Description: "PROJECT - CONTROL BUILDING #1" },
    card("New", "Office, Professional and Business")), null);
  assert.equal(verifyScope(office, details("New", "Other Non-Residential Buildings", "0", office.Description)), null);
  assert.equal(isBuildingCandidate({ ...office, Description: "PROJECT - OFFICE BUILDING TENANT IMPROVEMENT" }), false);
});

test("Maui accepts a primary apartment building with corroborated class and stated units", () => {
  const apartment = { ...permit, Description: "PROJECT - APARTMENT BLDG 5 (LOT C)" };
  const apartmentDetails = (units) => details("New", "Five or More Unit Buildings", units, apartment.Description);
  assert.equal(isBuildingCandidate(apartment), true);
  assert.deepEqual(verifyScope(apartment, apartmentDetails("32")), {
    Classification: "MULTIFAMILY", ProjectName: "New apartment building", Units: 32,
  });
  assert.equal(verifyScope(apartment, apartmentDetails("2")), null);
  assert.equal(verifyScope(apartment, apartmentDetails("0x20")), null);
  assert.equal(isBuildingCandidate({ ...apartment, Description: "PROJECT - MAINTENANCE/ STORAGE BLDG (LOT C)" }), false);
  assert.equal(isBuildingCandidate({ ...apartment, Description: "PROJECT - APARTMENT BLDG ADD/ALT" }), false);
  assert.equal(verifyScope(apartment, details("New", "Other Non-Residential Buildings", "32", apartment.Description)), null);
});

test("Maui rejects duplicate identities and out-of-window records before classifying", () => {
  const identities = { numbers: new Set(), cases: new Set() };
  validateSearchRow({ ...permit, IssueDate: "2026-12-03T14:13:28" }, "2026-12-01", "2026-12-03", identities);
  assert.throws(() => validateSearchRow(permit, "2026-12-01", "2026-12-03", identities), /repeated identity/);
  assert.throws(() => validateSearchRow(permit, "2026-12-01", "2026-12-02", identities), /out-of-window/);
});

test("Maui requires the abbreviated main dwelling with garage to pass full card checks", () => {
  const garage = { ...permit, Description: "PROJECT - MAIN DWELLING W/ATT GARAGE" };
  const card = (work, units, scope = garage.Description) => details(work, "Single Family Dwellings", units, scope);
  assert.equal(isBuildingCandidate(garage), true);
  assert.equal(verifyScope(garage, card("New", "1")).Units, 1);
  assert.equal(verifyScope(garage, card("Design Registration", "1")), null);
  assert.equal(verifyScope(garage, card("New", "2")), null);
  assert.equal(verifyScope(garage, card("New", "1", "PROJECT - GARAGE")), null);
  assert.equal(isBuildingCandidate({ ...garage, Description: garage.Description + " ADD/ALT" }), false);
});

test("EPIC recognizes only explicit dwelling scopes and withholds unrelated text", () => {
  const { buildingScope } = require("../hawaii_epic.cjs");
  const home = "Residential New Construction", business = "Non-Residential New Construction";
  const scope = (Description, CaseType = home, CaseStatus = "Issued") =>
    buildingScope({ CaseType, CaseWorkclass: CaseType, Description, CaseStatus });
  const example = "(1-PERMIT) New 1 Story, 1-unit, Single-Family Dwelling \r\n3 bedrooms, private contact\nWater Heater: 80 gallon (Solar - Panels only on Roof)";
  assert.deepEqual(scope(example), { ScopeSummary: "New single-family dwelling", StatedUnits: 1 });
  assert.equal(scope("(1-PERMIT) New Single-Family Dwelling\n2 bedrooms").StatedUnits, null);
  assert.equal(scope(example + "\nWork Started").ScopeSummary, "New single-family dwelling. Work started.");
  assert.equal(scope(example + "\nNo work started").ScopeSummary, "New single-family dwelling");
  assert.equal(scope(example + "\nWork Started?").ScopeSummary, "New single-family dwelling");
  assert.deepEqual(scope(example, business), {});
  assert.deepEqual(scope(example, home, "Applied"), {});
  for (const text of ["New retaining walls", "New Single-Family Dwelling addition", "New 2 units, Single-Family Dwelling",
    "Proposed ADU", "New Single-Family Dwelling\nAccessory dwelling", "Garage for New Single-Family Dwelling",
    "New Single-Family Dwelling\nAfter-the-fact", "New Single-Family Dwelling\nFoundation only", null]) {
    assert.deepEqual(scope(text), {});
  }
  const school = "New classroom building for Ernest Bowen De Silva Elementary School";
  assert.deepEqual(scope(school, business), { ScopeSummary: school });
  assert.deepEqual(scope(school + " - private info", business), {});
  assert.throws(() => scope(undefined), /work description/);
});

test("Maui identifies one failed request without retrying or masking access denial", async () => {
  const { awaitMaui } = require("../maui_mapps.cjs");
  let attempts = 0;
  const slow = async () => { attempts++; throw Error("page.evaluate: TimeoutError: signal timed out"); };
  const guard = async () => {};
  await assert.rejects(awaitMaui(slow(), "search page 8", guard), /timed out at search page 8/);
  assert.equal(attempts, 1);
  await assert.rejects(awaitMaui(Promise.reject(Error("locator.waitFor: Timeout 25000ms exceeded.")),
    "B2024-00449 issue date", guard), /B2024-00449 issue date/);
  await assert.rejects(awaitMaui(slow(), "search page 9", async () => { throw Error("HTTP 403"); }), /HTTP 403/);
  await assert.rejects(awaitMaui(Promise.reject(Error("bad response")), "search", guard), /bad response/);
  assert.equal(await awaitMaui(Promise.resolve(1), "search", guard), 1);
});
