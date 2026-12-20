---
layout: page
---

# How we check the data

We combine published sources with automated checks, but neither proves that every stop, schedule or location is definitely correct. See [reviewing a council's data](council-audit.md) for the review process and the [service registry](services-registry.md) for service-specific caveats.

## Sources and review

* **Scripted extraction:** AI-assisted council-specific Python scripts (`scripts/<council>.py`) extract published information from library services.
* **Source records:** Stops can include a `timetable` link; source files are archived under `raw/`.
* **Automated validation:** See [data checking and quality](validation.md) for checks and warnings, and [locations](geocoding.md) for provenance.

## Checking timetables and routes

[`scripts/audit_plausibility.py`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/scripts/audit_plausibility.py) runs automatically during `combine.py` and writes [`data/uk_mobile_library_plausibility.csv`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_plausibility.csv).\

It flags possible problems:

* **Travel-time mismatch (`travel_time_mismatch`):** Flags legs where OSRM road driving time exceeds the timetable gap (`next arrival - previous departure`) by more than `20 minutes` and more than `1.8x`.
* **Route doubling-back (`route_detour_reversal`):** Flags intermediate stops `B` in `(A -> B -> C)` that jump out `>3 km` and double back (`>6 km` excess and `>3.0x` direct `A -> C` distance).
* **Postcode conflict (`postcode_coordinate_mismatch`):** Flags stops whose map location is more than `5 km` from the centre of their postcode area. Check both against the source.
* **Long leg (`long_leg`):** Flags routed legs `>50 km` for review. These can be genuine journeys and are not necessarily  a mis-located stop. The flag includes the timetable gap.

Gaps may include breaks or other unlisted activities such as refuellling. A travel-time mismatch means estimated driving alone exceeds the available gap by the threshold. Routing estimates and timetables may still be wrong. Detour flags include the surrounding gaps, and all flags include `accuracy_tier` to help prioritise location checks.

Routes omitted for excessive travel time appear in the [omission report](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_route_omissions.csv), not the published-leg travel-time count. The [briefing](briefing.md) reports both.

## Annual FOI & council verification

The [`history/foi_tracking.csv`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/history/foi_tracking.csv) is used to record requests and responses, including whether coordinates or timetable verification were supplied.

### FOI request

The following is used as. atemplate for requesting information held by a local authority.

```text
Subject: Freedom of Information request: mobile library data

FAO library service:

I am working on the Mobile Libraries Data project, which brings together open information about mobile library services. I hope the data will also be useful to your service.

I would like to make a Freedom of Information request for the back-office or operational data you hold about your current mobile library service, rather than only the public-facing timetables. It may help to liaise with colleagues in the GIS or mapping team, or the team responsible for vehicle tracking.

I would be grateful for:

1. A list of scheduled public stops, including any stop names, localities, addresses, postcodes and geographic coordinates held. Please also provide any GIS records or relevant vehicle GPS or tracking records held that show where the vehicle stops. Coordinates in their existing coordinate system are fine.
2. The current timetable for those stops, including any held route or vehicle identifiers, days, arrival and departure times, frequency, dates and exceptions.
3. The number of mobile library vehicles currently in service, or a copy of any record held that identifies them.

Links to relevant published information would also be helpful. If coordinates or stop-location records are not held, please let me know.

Where held, I request the information in a machine-readable format such as CSV, Excel or GeoJSON, or ideally in its existing electronic format.

You can find out more about the project at: https://data.mobilelibraries.org/

Individual service datasets can be found at: https://github.com/LibrariesHacked/mobilelibraries-data/tree/main/data

You are welcome to use and share the data, subject to the source licences and attribution requirements.

Please could you also check your service's entry and let me know of any corrections or omissions? Corrections can be reported at:
https://github.com/LibrariesHacked/mobilelibraries-data/issues

If you cannot review the entry, please still provide the recorded information requested above.

Thank you for your help.

Yours faithfully,
```

For Scottish public authorities the applicable legislation is the Freedom of Information (Scotland) Act 2002; for authorities elsewhere in the UK it is normally the Freedom of Information Act 2000.
