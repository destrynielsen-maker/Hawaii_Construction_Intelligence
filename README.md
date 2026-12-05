# Hawaiʻi Construction Intelligence

The first collector covers Hawaiʻi County. Verified Residential New Construction and Non-Residential New Construction building permits from the County of Hawaiʻi EPIC public search, limited to records with an explicit issue date and a verified issuance status. Residential subtype and builder details remain unknown where the public search does not identify them. Covers Hawaiʻi County.

- [Dashboard](https://destrynielsen-maker.github.io/Hawaii_Construction_Intelligence/)
- [Permit JSON](https://destrynielsen-maker.github.io/Hawaii_Construction_Intelligence/data/permits.json)
- [Permit CSV](https://destrynielsen-maker.github.io/Hawaii_Construction_Intelligence/data/permits.csv)
- [Source health](https://destrynielsen-maker.github.io/Hawaii_Construction_Intelligence/data/sources.json)
- [Source health CSV](https://destrynielsen-maker.github.io/Hawaii_Construction_Intelligence/data/source-health.csv)
- [New construction RSS](https://destrynielsen-maker.github.io/Hawaii_Construction_Intelligence/feeds/new-construction.xml)

Read source health for the latest official issue date, last collection attempt, and last successful refresh. The dashboard shows issuer-level coverage. Stable identities use state, issuing jurisdiction, and the official permit number.

Pull requests run read-only source checks. Production runs persist retained data and report collection failures without clearing history.
