---
---

# How we check the data

We combine published sources with automated checks, but neither proves that
every stop, schedule or location is correct. See
[reviewing a council's data](council-audit.md) for the ongoing review process
and [data limitations](accuracy-audit-checkpoint.md) for caveats.

## Sources and review

* **Scripted extraction:** Council-specific Python scripts (`scripts/<council>.py`) extract published information. AI-assisted analysis or changes still need review against their sources.
* **Source records:** Stops can include a `timetable` link, and council source
  files are archived under `raw/`. Not every record has been checked against
  its source.
* **Automated validation:** [Data checking and quality](validation.md) explains
  the checks and warnings. [Location and map coordinates](geocoding.md)
  explains provenance and estimated accuracy.

## Checking timetables and routes

[`scripts/audit_plausibility.py`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/scripts/audit_plausibility.py) runs
automatically during `combine.py` and writes
[`data/uk_mobile_library_plausibility.csv`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_plausibility.csv).
It flags possible problems for review:

* **Travel-time mismatch (`travel_time_mismatch`):** Flags legs where OSRM road driving time exceeds the timetable gap (`next arrival - previous departure`) by more than `20 minutes` and more than `1.8x`. The gap includes any scheduled breaks between the stops.
* **Route doubling-back (`route_detour_reversal`):** Flags intermediate stops `B` in `(A -> B -> C)` that jump out `>3 km` and double back (`>6 km` excess and `>3.0x` direct `A -> C` distance).

* **Postcode conflict (`postcode_coordinate_mismatch`):** Flags stops whose map location is more than `5 km` from the centre of their postcode area. Check both against the source.
* **Long leg (`long_leg`):** Flags routed legs `>50 km` for review. These can be genuine journeys and are not, on their own, evidence of a mis-located stop. The flag includes the timetable gap.

Timetable gaps are not assumed to be continuous driving: a break, refuelling
or another unlisted activity may explain a long gap or an itinerary that
doubles back. Detour flags show the gaps around the stop for context. We do not
infer that a break or fuel stop occurred, or assign it an invented duration.
A travel-time mismatch means the estimated driving time alone exceeds the
available gap by the threshold; a break would use some of that same time, not
extend it. Routing estimates and timetable details may still be wrong.

All flags include `accuracy_tier` so non-exact stops (`postcode`, `street`, `community`) with high detours or impossible driving times can be prioritised for manual Street View or council verification.
Routes left out because estimated travel time exceeds the timetable are listed
in the [omission report](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_route_omissions.csv), not
in the published-leg travel-time count. The briefing reports both.

## Annual FOI & council verification

Use [`history/foi_tracking.csv`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/history/foi_tracking.csv) to record
requests and responses, including whether coordinates or timetable
verification were supplied. Entries are not evidence that a request was sent
or a service verified the data unless the corresponding fields say so.

### FOI request template

The requester can adapt this template for each service on
[WhatDoTheyKnow](https://www.whatdotheyknow.com/). Check its website and existing
requests first, address the authority or public body that holds the information,
and remove items already available in a suitable form. WhatDoTheyKnow publishes
requests and responses: do not request addresses, coordinates, names or other
details of individual home-delivery or private house-call recipients.
The tracker records a request only after it has actually been sent.

```text
Subject: Mobile library public stops, timetables and vehicles

Dear Information Governance Team,

Please provide the following information you hold about your current mobile
library service:

1. A list of scheduled public stops, including any stop names, localities,
   postcodes and geographic coordinates held.
2. The current timetable for those stops, including any held route or vehicle
   identifiers, days, arrival and departure times, frequency, dates and
   published exceptions.
3. The number of mobile library vehicles currently in service, or a copy of
   any record held that identifies them.

Please exclude personal addresses and identifying details of home-delivery or
private house-call recipients. If information is already publicly available,
please provide a link to it. Where held electronically, please provide the
information in a machine-readable format such as CSV or Excel.

If any part would exceed the applicable cost limit, please advise how I can
refine the request.

Yours faithfully,
[Your name]
```

For Scottish public authorities the applicable legislation is the Freedom of
Information (Scotland) Act 2002; for authorities elsewhere in the UK it is
normally the Freedom of Information Act 2000. A separate, voluntary request
to the library service can ask it to review our published data: FOI requests
seek recorded information, not a new verification exercise.
