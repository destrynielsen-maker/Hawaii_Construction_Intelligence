# Hawaiʻi Construction Intelligence

Hawaiʻi County uses the [EPIC public search](https://hawaiicountyhi-energovpub.tylerhost.net/Apps/SelfService#/search). An official issue date and an issued, completed or finaled status are required. The County’s Residential New Construction and Non-Residential New Construction classes also include ancillary structures. Only an explicit new single-family dwelling description enters the single-family feed. Units are reported only where the record states them. The remaining broad categories do not measure home counts. The collector publishes short work summaries and omits raw applicant text and unconfirmed contractor roles.

Maui County covers a subset of issued single-family main dwellings, apartment buildings and new office buildings. The [public MAPPS search](https://mapps2.co.maui.hi.us/EnerGov_Prod/SelfService#/search) supplies the official permit number and issue date. Each public permit card must agree on issuance and show `Nature of Work` as `New`. A main dwelling must be classed as `Single Family Dwellings` and show one new dwelling unit. An apartment building must be identified in the search and card descriptions, classed as `Five or More Unit Buildings`, and show at least five new dwelling units. The main dwelling check accepts the County’s shortened “W/ATT GARAGE” where the card confirms the same scope. Design registrations, disaster recovery, accessory structures and alterations remain outside this coverage. New office buildings require a matching Office, Professional and Business class.

- [Dashboard](https://destrynielsen-maker.github.io/Hawaii_Construction_Intelligence/)
- [Permit JSON](https://destrynielsen-maker.github.io/Hawaii_Construction_Intelligence/data/permits.json)
- [Permit CSV](https://destrynielsen-maker.github.io/Hawaii_Construction_Intelligence/data/permits.csv)
- [Source health](https://destrynielsen-maker.github.io/Hawaii_Construction_Intelligence/data/sources.json)
- [Source health CSV](https://destrynielsen-maker.github.io/Hawaii_Construction_Intelligence/data/source-health.csv)
- [New construction RSS](https://destrynielsen-maker.github.io/Hawaii_Construction_Intelligence/feeds/new-construction.xml)

Read source health for the latest official issue date, last collection attempt, and last successful refresh. The dashboard shows issuer-level coverage. Stable identities use state, issuing jurisdiction, and the official permit number.

Pull requests run read-only source checks. Production runs persist retained data and report collection failures without clearing history.

## Kauaʻi County planning

The separate planning reader publishes reviewed observations from [County Planning Commission records](https://www.kauai.gov/Government/Boards-and-Commissions/Planning-Commission). The intake covers selected housing and mixed-use docket entries and Subdivision Committee motions. The exports identify agenda, approved minutes and draft minutes as distinct evidence editions. Proposed lot counts describe the County packet. The dates are meeting dates.

A reviewer can append verified County document editions to `data/kauai-planning-intake.json` with meeting date, official URL, PDF hash, page and case identifiers. The ordinary refresh republishes the checked-in intake. Source health records the most recent completed review and most recent included meeting date. Kauaʻi issued-building coverage continues to await an authorized source.
