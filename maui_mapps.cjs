const { chromium } = require("playwright");
const { criteriaFor, validatePage } = require("./hawaii_epic.cjs");

const HOME = "https://mapps2.co.maui.hi.us/EnerGov_Prod/SelfService";
const ORIGIN = new URL(HOME).origin;
const SEARCH_PATH = "/energov_prod/selfservice/api/energov/search/search";
const BUILDING_TYPE = "Building Permit - New/Addition/Alteration";
const WORK_CLASS = "New/Addition/Alteration";
const DENIED = new Set([401, 403, 429]);
const PERMIT_NUMBER = /^B\d{4}-\d{5}$/;
const CASE_ID = /^[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}$/i;
const ISSUE_DATE = /^\d{4}-\d{2}-\d{2}T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d+)?$/;
const MAIN_DWELLING = /(?:^|[-–]\s*)MAIN (?:FARM )?DWELLING(?:\s+(?:W\s*\/\s*|WITH\s+)(?:ATTACHED (?:GARAGE|CARPORT)|ATT GARAGE))?\s*$/i;
const DWELLING = /(?:^|[-–]\s*)DWELLING\s*$/i;
const OFFICE_BUILDING = /(?:^|[-–]\s*)(?:NEW )?(?:MODULAR )?OFFICE BUILDING(?:\s*\/\s*DECK)?\s*$/i;
const APARTMENT_BUILDING = /(?:^|[-–]\s*)APARTMENT (?:BUILDING|BLDG\.?)(?:\s+[A-Z0-9-]+)?(?:\s+\(LOT [A-Z0-9-]+\))?\s*$/i;

function isBuildingCandidate(record) {
  return PERMIT_NUMBER.test(record.CaseNumber) && record.CaseType === BUILDING_TYPE &&
    record.CaseWorkclass === WORK_CLASS && record.CaseStatus === "Issued" &&
    [MAIN_DWELLING, DWELLING, APARTMENT_BUILDING, OFFICE_BUILDING]
      .some((scope) => scope.test(record.Description ?? ""));
}

function detailValue(lines, label) {
  const indices = lines.flatMap((line, index) => line === label ? [index] : []);
  if (indices.length !== 1 || !lines[indices[0] + 1]) {
    throw Error("Maui public permit card did not verify " + label);
  }
  return lines[indices[0] + 1];
}

function verifyScope(record, lines) {
  const matchingCase = lines.some((line) => line.split(/[^A-Z0-9-]/i).includes(record.CaseNumber));
  if (!matchingCase) throw Error("Maui public permit card did not verify permit " + record.CaseNumber);
  if (detailValue(lines, "Type:") !== BUILDING_TYPE || detailValue(lines, "Status:") !== "Issued") {
    throw Error("Maui public permit card type or issuance status changed for " + record.CaseNumber);
  }
  const [year, month, day] = record.IssueDate.slice(0, 10).split("-").map(Number);
  const cardDate = detailValue(lines, "Issue Date:").match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/)?.slice(1).map(Number);
  if (!cardDate || cardDate[0] !== month || cardDate[1] !== day || cardDate[2] !== year) {
    throw Error("Maui public permit card did not match the search issue date for " + record.CaseNumber);
  }
  if (detailValue(lines, "Nature of Work") !== "New") return null;
  const description = detailValue(lines, "Description:");
  const structure = detailValue(lines, "General Structure Class");
  const matches = (scope) => scope.test(description) && scope.test(record.Description);
  if (matches(OFFICE_BUILDING) && structure === "Office, Professional and Business") {
    return { Classification: "COMMERCIAL", ProjectName: "New office building", Units: null };
  }
  const singleFamily = matches(MAIN_DWELLING) || matches(DWELLING);
  const apartment = matches(APARTMENT_BUILDING);
  if (!singleFamily && !apartment) return null;
  const statedUnits = detailValue(lines, "Number of new dwelling units with this application");
  if (singleFamily && structure === "Single Family Dwellings" && statedUnits === "1" &&
      (matches(MAIN_DWELLING) || (matches(DWELLING) &&
        detailValue(lines, "Number of existing dwelling units on entire parcel") === "0"))) {
    return { Classification: "SINGLE_FAMILY", ProjectName: "New main dwelling", Units: 1 };
  }
  const units = Number(statedUnits);
  if (apartment &&
      structure === "Five or More Unit Buildings" && /^\d+$/.test(statedUnits) &&
      Number.isSafeInteger(units) && units >= 5) {
    return { Classification: "MULTIFAMILY", ProjectName: "New apartment building", Units: units };
  }
  return null;
}

function validateSearchRow(record, start, end, identities) {
  if (record?.ModuleName !== 2 || typeof record.CaseNumber !== "string" || !record.CaseNumber ||
      !CASE_ID.test(record.CaseId ?? "") || !ISSUE_DATE.test(record.IssueDate ?? "")) {
    throw Error("Maui public search returned an invalid permit identity or issue date");
  }
  // The search returns Hawaii civil time, including non-midnight timestamps.
  const issued = record.IssueDate.slice(0, 10);
  if (issued < start || issued > end || identities.numbers.has(record.CaseNumber) ||
      identities.cases.has(record.CaseId.toLowerCase())) {
    throw Error("Maui public search returned a repeated identity or an out-of-window issue date");
  }
  identities.numbers.add(record.CaseNumber);
  identities.cases.add(record.CaseId.toLowerCase());
}

function watchPage(page) {
  let refusal;
  page.on("response", (response) => {
    if (new URL(response.url()).origin === ORIGIN && DENIED.has(response.status())) refusal = response.status();
  });
  return async () => {
    if (refusal) throw Error("Maui public portal restricted guest access: HTTP " + refusal);
    if (new URL(page.url()).origin !== ORIGIN) throw Error("Unexpected Maui permit portal redirect");
    const body = await page.locator("body").innerText({ timeout: 5000 });
    if (/access denied|captcha|verify you are human|authentication required/i.test(body)) {
      throw Error("Maui public portal requires verification or authentication");
    }
    return body.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  };
}

// Wait for the original request only. Keep the 300-second collector budget
// and surface access refusals or incomplete pages as failures.
async function awaitMaui(operation, stage, guard) {
  try {
    return await operation;
  } catch (error) {
    if (!/timeout|timed out/i.test(error.message || "")) throw error;
    await guard();
    throw Error("Maui timed out at " + stage);
  }
}

async function search(context, start, end) {
  const page = await context.newPage();
  const guard = watchPage(page);
  try {
    const metadata = page.waitForResponse(
      (response) => new URL(response.url()).origin === ORIGIN &&
        /\/api\/energov\/search\/criteria$/i.test(new URL(response.url()).pathname),
      { timeout: 20_000 },
    );
    const [landing, published] = await Promise.all([
      page.goto(HOME + "#/search", { waitUntil: "domcontentloaded", timeout: 20_000 }), metadata,
    ]);
    await guard();
    if (landing?.status() !== 200 || published.status() !== 200) {
      throw Error("Maui public permit search is unavailable");
    }
    const template = await published.json();
    if (template.Success !== true || !Object.hasOwn(template.Result?.PermitCriteria ?? {}, "IssueDateFrom") ||
        !Object.hasOwn(template.Result.PermitCriteria, "IssueDateTo")) {
      throw Error("Maui public permit search did not publish issue-date criteria");
    }
    const endpoint = new URL("./search", published.url());
    if (endpoint.origin !== ORIGIN || endpoint.pathname.toLowerCase() !== SEARCH_PATH) {
      throw Error("Unexpected Maui public permit query endpoint");
    }
    const publishedHeaders = await published.request().allHeaders();
    const headers = Object.fromEntries(
      ["tenantid", "tenantname", "tyler-tenanturl", "tyler-tenant-culture"]
        .filter((header) => publishedHeaders[header]).map((header) => [header, publishedHeaders[header]]),
    );
    const identities = { numbers: new Set(), cases: new Set() };
    const candidates = [];
    let metadataForPage;
    let pageNumber = 1;
    do {
      const data = criteriaFor(template.Result, start, end, pageNumber);
      const query = page.evaluate(async ({ url, headers, data }) => {
        const result = await fetch(url, {
          method: "POST",
          headers: { ...headers, Accept: "application/json", "Content-Type": "application/json;charset=UTF-8" },
          body: JSON.stringify(data),
          signal: AbortSignal.timeout(35_000),
        });
        return { status: result.status, result: result.status === 200 ? await result.json() : null };
      }, { url: endpoint.href, headers, data });
      const response = await awaitMaui(query, "search page " + pageNumber, guard);
      await guard();
      if (response.status !== 200 || response.result?.Success !== true) {
        throw Error("Maui public permit search failed: HTTP " + response.status);
      }
      const result = response.result.Result;
      metadataForPage = validatePage(result, pageNumber, metadataForPage);
      for (const record of result.EntityResults) {
        validateSearchRow(record, start, end, identities);
        if (isBuildingCandidate(record)) candidates.push(record);
      }
      pageNumber++;
    } while (pageNumber <= metadataForPage.pages);
    return { count: metadataForPage.count, candidates };
  } finally {
    await page.close();
  }
}

async function verifyCandidate(context, record) {
  const page = await context.newPage();
  const guard = watchPage(page);
  const url = HOME + "#/permit/" + record.CaseId.toLowerCase();
  try {
    const response = await page.goto(url, { waitUntil: "domcontentloaded", timeout: 15_000 });
    if (response?.status() !== 200) throw Error("Maui public candidate card is unavailable");
    await awaitMaui(page.getByText("Issue Date:", { exact: true }).waitFor({ timeout: 25_000 }),
      record.CaseNumber + " issue date", guard);
    await guard();
    await page.getByText("More Info", { exact: true }).filter({ visible: true }).click({ timeout: 6_000 });
    await awaitMaui(page.getByText("Nature of Work", { exact: true }).waitFor({ timeout: 25_000 }),
      record.CaseNumber + " work description", guard);
    const lines = await guard();
    const scope = verifyScope(record, lines);
    if (!scope) return null;
    return {
      CaseNumber: record.CaseNumber,
      CaseId: record.CaseId.toLowerCase(),
      IssueDate: record.IssueDate.slice(0, 10),
      CaseStatus: record.CaseStatus,
      CaseType: record.CaseType,
      Address: record.Address?.FullAddress ?? record.AddressDisplay ?? null,
      City: record.Address?.City ?? null,
      ...scope,
    };
  } finally {
    await page.close();
  }
}

async function collect(start, end) {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    const context = await browser.newContext();
    const { count, candidates } = await search(context, start, end);
    const records = [];
    for (const record of candidates) {
      const verified = await verifyCandidate(context, record);
      if (verified) records.push(verified);
    }
    return { count, candidates: candidates.length, records };
  } finally {
    await browser.close();
  }
}

module.exports = { isBuildingCandidate, verifyScope, validateSearchRow, awaitMaui };

if (require.main === module) {
  const [start, end] = process.argv.slice(2);
  collect(start, end).then(
    (snapshot) => console.log(JSON.stringify(snapshot)),
    (error) => {
      console.error(String(error.message || "Maui public permit check failed").split("\n", 1)[0]);
      process.exitCode = 1;
    },
  );
}
