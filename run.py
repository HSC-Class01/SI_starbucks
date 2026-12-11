"""Build the annual Starbucks dashboard from SEC data or a saved filing snapshot."""
from __future__ import annotations

import argparse
import csv
from datetime import date
import io
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.error import URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "financials.json"
FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
ARCHIVE = "https://www.sec.gov/Archives/edgar/data"
METADATA_FIELDS = ("fiscal_year", "fiscal_year_end", "accession")
DERIVED_FIELDS = ("revenue_yoy_pct", "operating_margin_pct", "net_margin_pct", "current_ratio_pct", "free_cash_flow")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def download_facts(cik):
    email = os.environ.get("SEC_CONTACT_EMAIL", "").strip()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise ValueError("SEC_CONTACT_EMAIL 환경변수에 SEC 요청에 사용할 연락처를 설정하세요.")
    request = Request(FACTS.format(cik=cik), headers={
        "User-Agent": f"HSC-Class01 financial coursework {email}",
        "Accept": "application/json",
    })
    # A single Company Facts request avoids issuing a request per fiscal year.
    with urlopen(request, timeout=35) as response:
        return json.load(response)


def annual_fact(point, period):
    if point.get("form") != "10-K" or not point.get("end") or not point.get("accn"):
        return False
    if period == "instant":
        return "start" not in point
    if not point.get("start"):
        return False
    elapsed = date.fromisoformat(point["end"]) - date.fromisoformat(point["start"])
    return 350 <= elapsed.days <= 380


def index_facts(taxonomy, specification):
    indexed = {}
    for tag in specification["tags"]:
        by_period = {}
        for point in taxonomy.get(tag, {}).get("units", {}).get("USD", []):
            if annual_fact(point, specification["period"]) and type(point.get("val")) is int:
                key = (point["end"], point["accn"])
                by_period.setdefault(key, set()).add(point["val"])
        for key, amounts in by_period.items():
            if len(amounts) == 1:
                indexed.setdefault(key, next(iter(amounts)))
    return indexed


def history(company, mapping, facts, saved):
    if str(facts.get("cik")).zfill(10) != company["cik"]:
        raise ValueError("SEC 응답의 CIK가 저장소의 대상 기업과 일치하지 않습니다.")
    taxonomy = facts["facts"]["us-gaap"]
    series = {metric: index_facts(taxonomy, specification) for metric, specification in mapping.items()}
    ci_num = int(company["cik"])
    filings = dict(saved.get("filings", {}))
    records = {row["fiscal_year"]: row for row in saved.get("records", [])}
    saved_count = len(records)
    windows = {}
    for period_end, accession in series["revenue"]:
        fiscal_year = date.fromisoformat(period_end).year
        if fiscal_year >= company["start_year"]:
            windows.setdefault(fiscal_year, []).append((period_end, accession))
    if not windows:
        raise ValueError("SEC 응답에 연간 매출 자료가 없습니다.")

    for fiscal_year, choices in sorted(windows.items()):
        if fiscal_year in records:
            continue
        # Select the earliest accession with an internally complete annual statement.
        for period_end, accession in sorted(choices, key=lambda key: (key[1].split("-")[1:], key[0])):
            key = (period_end, accession)
            amounts = {metric: observations.get(key) for metric, observations in series.items()}
            if any(value is None for value in amounts.values()):
                continue
            for expense in ("capital_expenditures", "cash_dividends_paid"):
                amounts[expense] = abs(amounts[expense])
            if abs(amounts["assets"] - amounts["liabilities"] - amounts["equity"]) > 150_000:
                continue
            submission = accession.replace("-", "")
            filing_index = f"{ARCHIVE}/{ci_num}/{submission}/{accession}-index.htm"
            filings.setdefault(accession, {"filing_url": filing_index})
            records[fiscal_year] = {"fiscal_year": fiscal_year, "fiscal_year_end": period_end, "accession": accession, **amounts}
            break
        else:
            raise ValueError(f"FY{fiscal_year} 10-K에서 동일 공시 기준의 재무 항목을 모두 확인하지 못했습니다.")
    method = saved.get("method", "sec_companyfacts")
    if saved and len(records) > saved_count:
        method = "sec_10k_statements_and_companyfacts"
    return {"company": {key: company[key] for key in ("name", "ticker", "cik")}, "currency": "USD",
            "unit": "dollars", "method": method, "filings": filings, "records": list(records.values())}


def ratio(numerator, denominator):
    return round(numerator / denominator * 100, 4) if denominator else None


def normalize(snapshot, company, mapping):
    if snapshot["currency"] != "USD" or snapshot["unit"] != "dollars" or snapshot["company"]["cik"] != company["cik"]:
        raise ValueError("저장된 자료의 기업, 통화 또는 단위가 일치하지 않습니다.")
    rows = sorted(snapshot["records"], key=lambda row: row["fiscal_year"])
    years = [row["fiscal_year"] for row in rows]
    if not years or years != list(range(company["start_year"], years[-1] + 1)):
        raise ValueError(f"FY{company['start_year']}부터 이어지는 연간 자료에 누락 또는 중복이 있습니다.")
    normalized = []
    previous = None
    for source in rows:
        row = {field: source[field] for field in (*METADATA_FIELDS, *mapping)}
        fiscal_year = row["fiscal_year"]
        if date.fromisoformat(row["fiscal_year_end"]).year != fiscal_year or row["accession"] not in snapshot["filings"]:
            raise ValueError(f"FY{fiscal_year} 결산일 또는 공시 출처가 잘못되었습니다.")
        if any(type(row[field]) is not int for field in mapping):
            raise ValueError(f"FY{fiscal_year} 재무 항목은 USD 정수 금액이어야 합니다.")
        # The source tables can round each amount to the nearest USD 0.1 million.
        if abs(row["assets"] - row["liabilities"] - row["equity"]) > 150_000:
            raise ValueError(f"FY{fiscal_year} 자산과 부채·자본 합계가 일치하지 않습니다.")
        if min(row["revenue"], row["assets"], row["liabilities"]) <= 0 or min(row["capital_expenditures"], row["cash_dividends_paid"]) < 0:
            raise ValueError(f"FY{fiscal_year} 금액 또는 지출 부호가 잘못되었습니다.")
        row["revenue_yoy_pct"] = ratio(row["revenue"] - previous["revenue"], previous["revenue"]) if previous else None
        row["operating_margin_pct"] = ratio(row["operating_income"], row["revenue"])
        row["net_margin_pct"] = ratio(row["net_income"], row["revenue"])
        row["current_ratio_pct"] = ratio(row["current_assets"], row["current_liabilities"])
        row["free_cash_flow"] = row["operating_cash_flow"] - row["capital_expenditures"]
        normalized.append(row)
        previous = row
    return {**snapshot, "records": normalized}


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def publish(snapshot, mapping):
    rows = snapshot["records"]
    fields = (*METADATA_FIELDS, "filing_url", "currency", *mapping, *DERIVED_FIELDS)
    table = io.StringIO(newline="")
    writer = csv.DictWriter(table, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({**row, "currency": snapshot["currency"], "filing_url": snapshot["filings"][row["accession"]]["filing_url"]})
    manifest = {"company": snapshot["company"], "currency": snapshot["currency"], "form": "10-K",
                "first_fiscal_year": rows[0]["fiscal_year"], "last_fiscal_year": rows[-1]["fiscal_year"],
                "last_fiscal_year_end": rows[-1]["fiscal_year_end"], "records": len(rows)}
    outputs = {"financials.json": json_text(snapshot), "financials.csv": table.getvalue(), "manifest.json": json_text(manifest)}
    with tempfile.TemporaryDirectory(dir=ROOT) as directory:
        paths = {name: Path(directory) / name for name in outputs}
        for name, path in paths.items():
            path.write_text(outputs[name], encoding="utf-8")
        for name, path in paths.items():
            path.replace(ROOT / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--snapshot", type=Path, help="Rebuild from saved EDGAR statement observations without a network call.")
    inputs.add_argument("--companyfacts", type=Path, help="Read a downloaded SEC Company Facts response without a network call.")
    args = parser.parse_args()
    try:
        company = load_json(ROOT / "company.json")
        mapping = load_json(ROOT / "metric_mapping.json")
        if args.snapshot:
            snapshot = load_json(args.snapshot)
        else:
            saved = load_json(OUTPUT) if OUTPUT.exists() else {}
            facts = load_json(args.companyfacts) if args.companyfacts else download_facts(company["cik"])
            snapshot = history(company, mapping, facts, saved)
        normalized = normalize(snapshot, company, mapping)
        publish(normalized, mapping)
    except (OSError, URLError, ValueError, KeyError) as error:
        parser.exit(1, f"SEC 재무자료 갱신 실패: {error}\n")
    print(f"Wrote {len(normalized['records'])} fiscal years of SEC 10-K financials.")


if __name__ == "__main__":
    main()
