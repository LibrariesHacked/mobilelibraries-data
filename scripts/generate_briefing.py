"""
Generates docs/briefing.md deterministically from data/summary.json,
services.csv, and geocache/england_regions.json.
Called automatically by scripts/combine.py or standalone via:
    python scripts/generate_briefing.py
"""

import csv
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUMMARY_JSON = ROOT / 'data' / 'summary.json'
SERVICES_CSV = ROOT / 'services.csv'
REGIONS_JSON = ROOT / 'geocache' / 'england_regions.json'
BRIEFING_MD = ROOT / 'docs' / 'briefing.md'


def _active_in_year(rows, year):
    count = 0
    for r in rows:
        if r['status'].startswith('Active'):
            count += 1
        elif r['status'] == 'Discontinued':
            disc_date = r.get('service_discontinued_date', '')
            if disc_date[:4].isdigit() and int(disc_date[:4]) > year:
                count += 1
    return count


def _pct_change(start_val, end_val):
    if not start_val:
        return '0.0%'
    diff = end_val - start_val
    pct = (diff / start_val) * 100.0
    sign = '+' if diff > 0 else ''
    return f"{pct:.1f}% (`{sign}{diff}`)"


def generate_briefing():
    """Regenerate docs/briefing.md from summary.json, services.csv, and england_regions.json."""
    summary = json.loads(SUMMARY_JSON.read_text(encoding='utf-8'))
    svc = [
        r for r in csv.DictReader(open(SERVICES_CSV, encoding='utf-8'))
        if r.get('status') != 'Dissolved Historic Council'
    ]
    reg_map = json.loads(REGIONS_JSON.read_text(encoding='utf-8')) if REGIONS_JSON.exists() else {}

    nt = summary['national_totals']
    sc = summary['service_coverage']
    by_status = sc['by_status']
    acc = summary['coordinate_accuracy']
    coordinate_sources = summary['coordinate_sources']
    omissions = summary['route_omissions']

    snapshot = datetime.fromisoformat(summary['generated_at'])
    snapshot_label = snapshot.strftime('%B %Y')
    snapshot_year = snapshot.year

    active_pub = by_status.get('Active Verified', 0)
    active_no_tt = by_status.get('Active (No Public Timetable)', 0)
    active_ondemand = by_status.get('Active - On Demand', 0)
    active_total = active_pub + active_no_tt + active_ondemand
    suspended_total = by_status.get('Temporarily Suspended', 0)
    closed_total = by_status.get('Discontinued', 0)
    no_mobile_total = by_status.get('No Mobile (Urban/Home Delivery)', 0)
    total_auths = sc['total_active_library_authorities']
    partial_services = [r for r in svc if r.get('has_mobile_service', '').lower() == 'yes'
                        and 'partial coverage:' in r.get('notes', '').lower()]

    # Nation breakdown
    by_code = {a['local_authority_code']: a for a in summary['authorities']}
    nations_order = ['England', 'Scotland', 'Wales', 'Northern Ireland']
    nation_rows = defaultdict(list)
    nation_metrics = defaultdict(lambda: {'vans': 0, 'distinct': 0, 'stops': 0, 'km': 0.0})

    for r in svc:
        nat = r['nation']
        nation_rows[nat].append(r)
        a = by_code.get(r['local_authority_code'])
        if a:
            nation_metrics[nat]['vans'] += a['vehicles']
            nation_metrics[nat]['distinct'] += a['distinct_stop_locations']
            nation_metrics[nat]['stops'] += a['stops']
            nation_metrics[nat]['km'] += a['distance_km']

    # English regions breakdown
    region_rows = defaultdict(list)
    for r in svc:
        if r['nation'] == 'England':
            reg = reg_map.get(r['local_authority_code'], 'Other')
            region_rows[reg].append(r)

    # Cohort over time
    cohort_years = list(range(2010, snapshot_year + 1, 2))
    if not cohort_years or cohort_years[-1] != snapshot_year:
        cohort_years.append(snapshot_year)
    table_years = [year for year in (2010, 2015, 2020) if year < snapshot_year] + [snapshot_year]
    cohort_vals = [_active_in_year(svc, y) for y in cohort_years]
    cohort_2010 = cohort_vals[0]
    cohort_change_pct = ((cohort_2010 - active_total) / cohort_2010 * 100.0) if cohort_2010 else 0.0

    lines = [
        '---',
        '---',
        '',
        '# UK mobile libraries data briefing',
        '',
        f"Summary of UK mobile library provision, routes, location accuracy, and known data limits ({snapshot_label} snapshot).",
        '',
        '> **Use with care:** These figures are not an official census or a count of stops operating today. Records cover different timetable periods, not all locations have a confirmed source, and automated checks cannot prove the data is correct. See the [data limitations](accuracy-audit-checkpoint.md).',
        '',
        *([f"> **Incomplete coverage:** {', '.join(r['local_authority'] for r in partial_services)} have partial or approximate datasets. See the [service registry](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/services.csv) and [data limitations](accuracy-audit-checkpoint.md) for details.", '']
          if partial_services else []),
        '## Headline figures',
        '',
        f"* **Active services:** **{active_total}** of **{total_auths}** UK library authorities run a mobile library (**{active_pub}** with stop or area datasets, **{active_no_tt}** active without stop datasets, **{active_ondemand}** on-demand).",
        f"* **Other authorities:** **{suspended_total}** temporarily suspended; **{closed_total}** closed since 2011; **{no_mobile_total}** with static branches and/or home delivery only.",
        f"* **Stops & fleet ({active_pub} published services):** **{nt['distinct_stop_locations']:,}** named stop/area combinations (**{nt['stops']:,}** schedule records), **{nt['routes']:,}** routes, and **{nt['active_vehicles']}** vehicles recorded in those datasets. Names do not establish distinct physical stops.",
        f"* **Road travel:** **{nt['distance_km']:,.1f} km ({nt['distance_miles']:,.1f} miles)** across **{nt['trips']:,}** road legs (**{nt['duration_hours']:,.1f}** driving hours; avg **{nt['average_trip_distance_km']} km / {nt['average_trip_duration_minutes']} min** per leg).",
        '',
        '## Breakdown by nation',
        '',
        '| Nation | Authorities | Active (Published) | Active (Other) | Suspended | Closed | No Mobile | Vans | Named stops/areas | Schedule records | Road km |',
        '| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |',
    ]

    for nat in nations_order:
        rows = nation_rows[nat]
        c = Counter(r['status'] for r in rows)
        m = nation_metrics[nat]
        pub = c.get('Active Verified', 0)
        oth = c.get('Active (No Public Timetable)', 0) + c.get('Active - On Demand', 0)
        suspended = c.get('Temporarily Suspended', 0)
        cls = c.get('Discontinued', 0)
        nom = c.get('No Mobile (Urban/Home Delivery)', 0)
        lines.append(
            f"| {nat} | {len(rows)} | {pub} | {oth} | {suspended} | {cls} | {nom} | "
            f"{m['vans']} | {m['distinct']:,} | {m['stops']:,} | {m['km']:,.1f} |"
        )

    lines.append(
        f"| **UK total** | **{total_auths}** | **{active_pub}** | **{active_no_tt + active_ondemand}** | "
        f"**{suspended_total}** | **{closed_total}** | **{no_mobile_total}** | **{nt['active_vehicles']}** | "
        f"**{nt['distinct_stop_locations']:,}** | **{nt['stops']:,}** | **{nt['distance_km']:,.1f}** |"
    )

    lines.extend([
        '',
        f"## Service provision over time (2010–{cohort_years[-1]})",
        '',
        f"Of the **{cohort_2010}** councils counted here (`{active_total}` active + `{closed_total}` closed), **{cohort_change_pct:.1f}%** have ended their service. This estimate assumes currently active services were running in 2010 and excludes temporarily suspended services:",
        '',
        '```mermaid',
        'xychart-beta',
        f'    title "Active UK mobile library services (selected cohort of {cohort_2010})"',
        f'    x-axis [{", ".join(str(y) for y in cohort_years)}]',
        '    y-axis "Services operating" 40 --> 115',
        f'    line [{", ".join(str(v) for v in cohort_vals)}]',
        '```',
        '',
        '### By nation',
        '',
        f"| Nation | Authorities | {' | '.join(str(year) for year in table_years)} | Change (2010–{snapshot_year}) |",
        '| ' + ' | '.join([':---'] * (len(table_years) + 3)) + ' |',
    ])

    for nat in nations_order:
        rows = nation_rows[nat]
        counts = [_active_in_year(rows, year) for year in table_years]
        lines.append(f"| {nat} | {len(rows)} | {' | '.join(str(count) for count in counts)} | "
                     f"{_pct_change(_active_in_year(rows, 2010), counts[-1])} |")

    uk_counts = [_active_in_year(svc, year) for year in table_years]
    lines.append(
        f"| **UK total** | **{total_auths}** | {' | '.join(f'**{count}**' for count in uk_counts)} | "
        f"**-{cohort_change_pct:.1f}% (`-{closed_total}`)** |"
    )

    lines.extend([
        '',
        '### By English region',
        '',
        f"| Region | Authorities | {' | '.join(str(year) for year in table_years)} | Change (2010–{snapshot_year}) |",
        '| ' + ' | '.join([':---'] * (len(table_years) + 3)) + ' |',
    ])

    for reg in sorted(region_rows):
        rows = region_rows[reg]
        counts = [_active_in_year(rows, year) for year in table_years]
        lines.append(f"| {reg} | {len(rows)} | {' | '.join(str(count) for count in counts)} | "
                     f"{_pct_change(_active_in_year(rows, 2010), counts[-1])} |")

    # Top 8 largest active services by distinct stops
    top8 = sorted(summary['authorities'], key=lambda x: x['distinct_stop_locations'], reverse=True)[:8]
    lines.extend([
        '',
        '### Largest active services',
        '',
        '| Authority | Named stops/areas | Schedule records | Vans | Road km |',
        '| :--- | :--- | :--- | :--- | :--- |',
    ])
    for a in top8:
        lines.append(
            f"| {a['local_authority']} | {a['distinct_stop_locations']:,} | {a['stops']:,} | "
            f"{a['vehicles']} | {a['distance_km']:,.1f} |"
        )

    source_groups = Counter()
    for source, count in coordinate_sources.items():
        if source in ('council_gis', 'council_map_estimate'):
            group = 'Council map'
        elif source in ('osm_search', 'osm_settlement', 'osm_area'):
            group = 'OpenStreetMap'
        elif source == 'postcode_api':
            group = 'Postcode lookup'
        elif source == 'manual_override':
            group = 'Reviewed manual override'
        elif source == 'unlocated':
            group = 'No coordinate'
        elif source == 'source_review_pending':
            group = 'Source documentation pending'
        else:
            group = f'Other recorded source ({source})'
        source_groups[group] += count

    lines.extend([
        '',
        '## Coordinate sources',
        '',
        'These counts describe the recorded sources for stop records, not distinct places. A recorded source does not prove the exact stopping position. Some locations still need their sources checked.',
        '',
        '| Recorded method | Stop records |',
        '| :--- | ---: |',
    ])
    for group, count in sorted(source_groups.items()):
        lines.append(f'| {group} | {count:,} |')

    lines.extend([
        '',
        '## Location accuracy',
        '',
        'Each record has an estimated location grade in [`data/uk_mobile_library_stops_accuracy.csv`](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_stops_accuracy.csv). The grades and distances are only estimates; they do not prove where the vehicle stops:',
        '',
        f"* **Higher-detail locations (`{acc['high_confidence_total']['percentage']}%`, `{acc['high_confidence_total']['count']:,}` stop records):** **{acc['exact']['count']:,}** council map coordinates or reviewed overrides (`5–10 m`) and **{acc['landmark']['count']:,}** mapped landmarks (`35 m`). A map coordinate still needs to be checked against the stop.",
        f"* **Postcode-labelled (`{acc['moderate_confidence_total']['percentage']}%`, `{acc['moderate_confidence_total']['count']:,}` records):** Estimated distance `{acc.get('postcode_radius_stats_m', {}).get('min', 25)}–{acc.get('postcode_radius_stats_m', {}).get('max', 1500):,} m`, median `{acc.get('postcode_radius_stats_m', {}).get('median', 60)} m`. The label alone does not prove the coordinate was derived from a postcode.",
        f"* **Low confidence (`{acc['low_confidence_total']['percentage']}%`, `{acc['low_confidence_total']['count']:,}` stops):** **{acc['street']['count']:,}** street estimates (`300–400 m`) + **{acc['community']['count']:,}** area, village, shared-point or conflicting-location estimates (at least `1,000 m`; some source disagreements are much larger).",
        f"* **Not located (`{acc['unlocated']['percentage']}%`, `{acc['unlocated']['count']:,}` stops):** these stops are listed without coordinates, including locations still to be checked.",
        '',
        '### Location accuracy by nation',
        '',
        '| Nation | Stops | Exact | Landmark | High total | Moderate (Postcode) | Street | Community | Low total |',
        '| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |',
    ])

    by_nat_acc = acc.get('by_nation', {})
    for nat in nations_order:
        na = by_nat_acc.get(nat)
        if not na:
            continue
        lines.append(
            f"| {nat} | {na['stops']:,} | {na['exact']['count']:,} ({na['exact']['percentage']}%) | "
            f"{na['landmark']['count']:,} ({na['landmark']['percentage']}%) | "
            f"**{na['high_confidence_total']['percentage']}%** ({na['high_confidence_total']['count']:,}) | "
            f"{na['moderate_confidence_total']['percentage']}% ({na['moderate_confidence_total']['count']:,}) | "
            f"{na['street']['count']:,} | {na['community']['count']:,} | "
            f"{na['low_confidence_total']['percentage']}% ({na['low_confidence_total']['count']:,}) |"
        )

    lines.extend([
        f"| **UK total** | **{nt['stops']:,}** | **{acc['exact']['count']:,} ({acc['exact']['percentage']}%)** | "
        f"**{acc['landmark']['count']:,} ({acc['landmark']['percentage']}%)** | "
        f"**{acc['high_confidence_total']['percentage']}% ({acc['high_confidence_total']['count']:,})** | "
        f"**{acc['moderate_confidence_total']['percentage']}% ({acc['moderate_confidence_total']['count']:,})** | "
        f"**{acc['street']['count']:,}** | **{acc['community']['count']:,}** | "
        f"**{acc['low_confidence_total']['percentage']}% ({acc['low_confidence_total']['count']:,})** |",
        '',
        '### Routing & timetable plausibility by nation',
        '',
        'These are review flags, not confirmed errors. Gaps can include breaks, refuelling or unlisted activity; they are not assumed to be continuous driving. Travel-time flags compare estimated driving alone with the available gap, without assigning a break duration. Travel-time and long-leg checks below use published route legs; routes left out are counted separately after the table. The non-exact column counts flags, not necessarily different stops.',
        '',
        '| Nation | Total flags | Travel-time mismatches | Detour reversals | Postcode conflicts | Legs over 50 km | Non-exact flags | Flags per 100 stops |',
        '| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |',
    ])

    plaus = summary.get('plausibility_audit', {})
    by_nat_plaus = plaus.get('by_nation', {})
    for nat in nations_order:
        pn = by_nat_plaus.get(nat, {})
        st_tot = nation_metrics[nat]['stops']
        ne = pn.get('non_exact_flagged', 0)
        pct_ne = round(ne / st_tot * 100, 1) if st_tot else 0.0
        lines.append(
            f"| {nat} | {pn.get('total_flags', 0):,} | {pn.get('travel_time_mismatch', 0):,} | "
            f"{pn.get('route_detour_reversal', 0):,} | {pn.get('postcode_coordinate_mismatch', 0):,} | "
            f"{pn.get('long_leg', 0):,} | {ne:,} | {pct_ne}% |"
        )

    uk_ne = plaus.get('non_exact_flagged', 0)
    uk_pct_ne = round(uk_ne / nt['stops'] * 100, 1) if nt['stops'] else 0.0
    lines.extend([
        f"| **UK total** | **{plaus.get('total_flags', 0):,}** | **{plaus.get('travel_time_mismatch', 0):,}** | "
        f"**{plaus.get('route_detour_reversal', 0):,}** | **{plaus.get('postcode_coordinate_mismatch', 0):,}** | "
        f"**{plaus.get('long_leg', 0):,}** | **{uk_ne:,}** | **{uk_pct_ne}%** |",
        '',
        f"**Routes left out:** {omissions['total']:,} route groups, including {omissions['missing_coordinates']:,} with missing locations and {omissions['travel_time']:,} where estimated travel time is much longer than the timetable allows. Another {omissions['other']:,} have other issues. See the [route omission report](https://github.com/LibrariesHacked/mobilelibraries-data/blob/main/data/uk_mobile_library_route_omissions.csv) for each reason. These groups are not included in the published-leg travel-time figures above.",
        '',
        f"**Partial routes:** {summary['partial_route_groups']:,} route groups have separately routed sections around unlocated private visits. The gaps and journeys across them are not shown.",
        '',
        '## Data gaps & limits',
        '',
        f"* **Active services without stop datasets:** {', '.join(r['local_authority'] for r in svc if r['status'] == 'Active (No Public Timetable)') or 'None recorded'}.",
        f"* **Temporarily suspended services:** {', '.join(r['local_authority'] for r in svc if r['status'] == 'Temporarily Suspended') or 'None recorded'}.",
        '* **Historical coverage:** [`history/`](https://github.com/LibrariesHacked/mobilelibraries-data/tree/main/history/) contains some older stop and vehicle records, but coverage is incomplete.',
        '',
    ])

    BRIEFING_MD.write_text('\n'.join(lines), encoding='utf-8', newline='\n')
    print(f"✓ Generated {BRIEFING_MD.name}")


if __name__ == '__main__':
    generate_briefing()
