"""
Assign the `start` field of a mobile library stop as the schema defines it:
"the first date at which the stop will be visited" (schema.librarydata.uk), so that
`start` + `frequency` expands to the real visit dates.

Scrapers pass the date their source says the timetable cycle begins (the first day of
"Week 1"), and this returns the first visit date for each stop. Where a source lists
real visit dates, use the earliest of those instead and don't call this.

    from start_dates import first_visit_date
    'Start': first_visit_date('2026-10-05', day, frequency, route)

validate.py fails any row whose `start` doesn't fit its `day` and `frequency`.
"""

import re
from datetime import date, timedelta

WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
BYDAY_CODES = {'MO': 0, 'TU': 1, 'WE': 2, 'TH': 3, 'FR': 4, 'SA': 5, 'SU': 6}
WEEK_RE = re.compile(r'\bweek\s*(\d+)', re.IGNORECASE)
INTERVAL_RE = re.compile(r'FREQ=WEEKLY;INTERVAL=(\d+)$')
BYDAY_RE = re.compile(r'FREQ=MONTHLY;BYDAY=(.+)$')


def _next_weekday(anchor, weekday):
    return anchor + timedelta(days=(weekday - anchor.weekday()) % 7)


def _nth_weekday(year, month, n, weekday):
    first = date(year, month, 1)
    d = first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))
    return d if d.month == month else None


def _next_monthly(anchor, byday):
    """First date on or after anchor that is any of the nth weekdays in byday (e.g. '2WE,4WE')."""
    rules = []
    for token in byday.split(','):
        m = re.fullmatch(r'([1-5])(MO|TU|WE|TH|FR|SA|SU)', token.strip())
        if not m:
            raise ValueError(f"Unsupported BYDAY rule: {token}")
        rules.append((int(m.group(1)), BYDAY_CODES[m.group(2)]))
    year, month = anchor.year, anchor.month
    for _ in range(14):
        candidates = [d for n, wd in rules if (d := _nth_weekday(year, month, n, wd)) and d >= anchor]
        if candidates:
            return min(candidates)
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    raise ValueError(f"No date found for {byday} after {anchor}")


def first_visit_date(reference, day, frequency, route=''):
    """
    First visit date (ISO) for a stop.

    reference: ISO date the source says the cycle begins (the first day of "Week 1").
    day: weekday name the stop is visited.
    frequency: RFC 5545 rule, `FREQ=WEEKLY;INTERVAL=N` or `FREQ=MONTHLY;BYDAY=nXX`.
    route: route label; a "Week N" label (N <= INTERVAL) starts N-1 weeks after the reference.
    """
    anchor = date.fromisoformat(reference)
    if day not in WEEKDAYS:
        raise ValueError(f"Unknown day: {day!r}")
    interval = INTERVAL_RE.match(frequency)
    if interval:
        week = WEEK_RE.search(route or '')
        if week and 1 < int(week.group(1)) <= int(interval.group(1)):
            anchor += timedelta(weeks=int(week.group(1)) - 1)
        return _next_weekday(anchor, WEEKDAYS.index(day)).isoformat()
    monthly = BYDAY_RE.match(frequency)
    if monthly:
        return _next_monthly(anchor, monthly.group(1)).isoformat()
    raise ValueError(f"Unsupported frequency: {frequency!r}")


def start_issue(row):
    """Return why `start` doesn't fit `day`/`frequency` for a row dict, or '' if consistent."""
    start, day, freq = row.get('start', ''), row.get('day', ''), row.get('frequency', '')
    try:
        d = date.fromisoformat(start)
    except ValueError:
        return f"start '{start}' is not an ISO date"
    if INTERVAL_RE.match(freq):
        if WEEKDAYS[d.weekday()] != day:
            return f"start {start} is a {WEEKDAYS[d.weekday()]} but day is {day}"
    elif BYDAY_RE.match(freq):
        try:
            if first_visit_date(start, day, freq) != start:
                return f"start {start} is not on {freq.split('=')[-1]}"
        except ValueError as e:
            return str(e)
    return ''
