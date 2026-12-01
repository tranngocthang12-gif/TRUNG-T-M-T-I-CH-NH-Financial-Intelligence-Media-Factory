"""Read-only Q05-A diagnosis. No writes, no network, no price repairs."""
import argparse
import csv
import json
from pathlib import Path

from decision_support.market_evidence import audit_legacy_session


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", required=True)
    parser.add_argument("--prices", required=True, type=Path)
    parser.add_argument("--calendar", required=True, type=Path)
    parser.add_argument("--expected-ticker", action="append", dest="tickers")
    args = parser.parse_args()
    try:
        report = audit_legacy_session(args.prices.read_bytes(), args.calendar.read_bytes(),
                                      args.date, expected_tickers=args.tickers)
        print(json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2, allow_nan=False))
    except (OSError, UnicodeError, ValueError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
