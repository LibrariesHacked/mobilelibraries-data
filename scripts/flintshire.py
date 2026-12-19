"""Flintshire mobile library source requirements."""

COUNCIL_URL = 'https://www.flintshire.gov.uk/en/Resident/Contact-Us/Flintshire-Connects.aspx'


def main():
    raise RuntimeError(
        'Flintshire cannot be refreshed: a complete current mobile library timetable '
        f'with visit dates is required. {COUNCIL_URL} describes only the '
        'Connects-supported stops and does not include the full service.'
    )


if __name__ == '__main__':
    main()
