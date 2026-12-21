"""
Generate docs/briefing.md from the data and the briefing template.
Called automatically by scripts/combine.py or standalone via:
    python scripts/generate_briefing.py
"""

import csv
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, StrictUndefined

ROOT = Path(__file__).resolve().parent.parent
SUMMARY_JSON = ROOT / 'data' / 'summary.json'
SERVICES_CSV = ROOT / 'services.csv'
BRIEFING_TEMPLATE = ROOT / 'templates' / 'briefing.md.j2'
BRIEFING_MD = ROOT / 'docs' / 'briefing.md'


def generate_briefing():
    """Regenerate the briefing from the published data and template."""
    summary = json.loads(SUMMARY_JSON.read_text(encoding='utf-8'))
    with SERVICES_CSV.open(encoding='utf-8', newline='') as stream:
        svc = [r for r in csv.DictReader(stream)
               if r.get('status') != 'Dissolved Historic Council']
    nt = summary['national_totals']
    sc = summary['service_coverage']
    by_status = sc['by_status']
    acc = summary['coordinate_accuracy']
    snapshot = datetime.fromisoformat(summary['generated_at'])

    active_pub = by_status.get('Active Verified', 0)
    active_no_tt = by_status.get('Active (No Public Timetable)', 0)
    active_ondemand = by_status.get('Active - On Demand', 0)
    active_total = active_pub + active_no_tt + active_ondemand
    suspended_total = by_status.get('Temporarily Suspended', 0)
    closed_total = by_status.get('Discontinued', 0)
    no_mobile_total = by_status.get('No Mobile (Urban/Home Delivery)', 0)
    total_auths = sc['total_active_library_authorities']
    partial_services = [r['local_authority'] for r in svc if r.get('has_mobile_service', '').lower() == 'yes'
                        and 'partial coverage:' in r.get('notes', '').lower()]

    nations_order = ['England', 'Scotland', 'Wales', 'Northern Ireland']
    nation_rows = defaultdict(list)
    for r in svc:
        nat = r['nation']
        nation_rows[nat].append(r)

    nation_breakdown = []
    for nat in nations_order:
        rows = nation_rows[nat]
        counts = Counter(r['status'] for r in rows)
        nation_breakdown.append({
            'name': nat, 'authorities': len(rows),
            'published': counts.get('Active Verified', 0),
            'other': counts.get('Active (No Public Timetable)', 0) + counts.get('Active - On Demand', 0),
            'suspended': counts.get('Temporarily Suspended', 0),
            'closed': counts.get('Discontinued', 0),
            'no_mobile': counts.get('No Mobile (Urban/Home Delivery)', 0),
        })

    source_groups = Counter()
    for source, count in summary['coordinate_sources'].items():
        if source in ('council_gis', 'council_map_estimate'):
            group = 'Council map or GIS'
        elif source in ('osm_search', 'osm_settlement', 'osm_area'):
            group = 'OpenStreetMap'
        elif source == 'postcode_api':
            group = 'Postcodes.io postcode lookup'
        elif source == 'place_api':
            group = 'Postcodes.io place lookup'
        elif source == 'manual_override':
            group = 'Reviewed manual override'
        elif source == 'community_reference':
            group = 'Community reference'
        elif source == 'unlocated':
            group = 'No coordinate'
        elif source == 'source_review_pending':
            group = 'Source documentation pending'
        else:
            group = f'Other recorded source ({source})'
        source_groups[group] += count

    plaus = summary.get('plausibility_audit', {})
    nation_plausibility = []
    for nat in nations_order:
        pn = plaus.get('by_nation', {}).get(nat, {})
        stops = acc.get('by_nation', {}).get(nat, {}).get('stops', 0)
        non_exact = pn.get('non_exact_flagged', 0)
        nation_plausibility.append({
            'name': nat, 'flags': pn,
            'non_exact_percentage': round(non_exact / stops * 100, 1) if stops else 0.0,
        })
    uk_ne = plaus.get('non_exact_flagged', 0)

    environment = Environment(
        autoescape=False, undefined=StrictUndefined, keep_trailing_newline=True,
        trim_blocks=True, lstrip_blocks=True,
    )
    environment.filters['number'] = lambda value: f'{value:,}'
    environment.filters['decimal'] = lambda value: f'{value:,.1f}'
    template = environment.from_string(BRIEFING_TEMPLATE.read_text(encoding='utf-8'))
    briefing = template.render(
        snapshot_label=snapshot.strftime('%B %Y'),
        nt=nt, acc=acc, omissions=summary['route_omissions'],
        partial_route_groups=summary['partial_route_groups'], partial_services=partial_services,
        active_pub=active_pub, active_no_tt=active_no_tt, active_ondemand=active_ondemand,
        active_total=active_total, suspended_total=suspended_total, closed_total=closed_total,
        no_mobile_total=no_mobile_total, total_auths=total_auths,
        nation_breakdown=nation_breakdown, nations_order=nations_order,
        source_groups=sorted(source_groups.items()), plaus=plaus, nation_plausibility=nation_plausibility,
        uk_non_exact_percentage=round(uk_ne / nt['stops'] * 100, 1) if nt['stops'] else 0.0,
        postcode_radius_stats=acc.get('postcode_radius_stats_m', {}),
        active_without_data=[r['local_authority'] for r in svc if r['status'] == 'Active (No Public Timetable)'],
        suspended_services=[r['local_authority'] for r in svc if r['status'] == 'Temporarily Suspended'],
    )
    BRIEFING_MD.write_text(briefing, encoding='utf-8', newline='\n')
    print(f"✓ Generated {BRIEFING_MD.name}")


if __name__ == '__main__':
    generate_briefing()
