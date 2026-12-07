# Hawaiʻi Construction Intelligence

The first collector covers Hawaiʻi County. Verified Residential New Construction and Non-Residential New Construction building permits from the County of Hawaiʻi EPIC public search, limited to records with an explicit issue date and a verified issuance status. Residential subtype and builder details remain unknown where the public search does not identify them. Covers Hawaiʻi County.

Maui County covers a subset of issued single-family main dwellings. The [public MAPPS search](https://mapps2.co.maui.hi.us/EnerGov_Prod/SelfService#/search) supplies the official permit number and issue date. Each public permit card must agree on issuance and show `Nature of Work` as `New`, `General Structure Class` as `Single Family Dwellings`, and one new dwelling unit in More Info. The mixed permit class includes several other kinds of work. The collector covers ordinary main dwelling permits that meet those checks. Disaster recovery, accessory dwellings, additions, and other building types fall outside that scope.

- [Dashboard](https://destrynielsen-maker.github.io/Hawaii_Construction_Intelligence/)
- [Permit JSON](https://destrynielsen-maker.github.io/Hawaii_Construction_Intelligence/data/permits.json)
- [Permit CSV](https://destrynielsen-maker.github.io/Hawaii_Construction_Intelligence/data/permits.csv)
- [Source health](https://destrynielsen-maker.github.io/Hawaii_Construction_Intelligence/data/sources.json)
- [Source health CSV](https://destrynielsen-maker.github.io/Hawaii_Construction_Intelligence/data/source-health.csv)
- [New construction RSS](https://destrynielsen-maker.github.io/Hawaii_Construction_Intelligence/feeds/new-construction.xml)

Read source health for the latest official issue date, last collection attempt, and last successful refresh. The dashboard shows issuer-level coverage. Stable identities use state, issuing jurisdiction, and the official permit number.

Pull requests run read-only source checks. Production runs persist retained data and report collection failures without clearing history.
