"""OpenDART financial statement collector and static-dashboard data generator."""
from __future__ import annotations
import argparse, json, os, re
from pathlib import Path
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
API = "https://opendart.fss.or.kr/api/fnlttSinglAcntAll.json"

def load(name):
    return json.loads((ROOT / "config" / name).read_text(encoding="utf-8"))

def number(value):
    if value is None: return None
    s = re.sub(r"[^0-9.-]", "", str(value))
    return float(s) if s not in ("", "-", ".") else None

def fetch(api_key, corp_code, year, report_code):
    r = requests.get(API, params={"crtfc_key":api_key,"corp_code":corp_code,"bsns_year":year,"reprt_code":report_code,"fs_div":"CFS"}, timeout=45)
    r.raise_for_status(); data = r.json()
    if data.get("status") != "000": return []
    return data.get("list", [])

def pick(rows, aliases):
    # Prefer consolidated income/balance rows. Exact account-name matching avoids accidental subtotal mixing.
    for alias in aliases:
        for row in rows:
            if row.get("account_nm", "").strip() == alias:
                return number(row.get("thstrm_amount")), row.get("currency", "KRW")
    return None, "KRW"

def ratios(row):
    g=lambda k: row.get(k)
    div=lambda a,b: round(a/b*100,2) if a is not None and b not in (None,0) else None
    row["operating_margin_pct"] = div(g("operating_income"),g("revenue"))
    row["net_margin_pct"] = div(g("net_income"),g("revenue"))
    row["debt_to_equity_pct"] = div(g("liabilities"),g("equity"))
    row["current_ratio_pct"] = div(g("current_assets"),g("current_liabilities"))
    row["roa_pct"] = div(g("net_income"),g("assets"))
    row["roe_pct"] = div(g("net_income"),g("equity"))
    return row

def main():
    p=argparse.ArgumentParser(); p.add_argument("--demo",action="store_true"); args=p.parse_args()
    company, mapping = load("company.json"), load("metric_mapping.json")
    api_key=os.getenv("DART_API_KEY","")
    if not args.demo and (not api_key or company["corp_code"].startswith("REPLACE")):
        raise SystemExit("DART_API_KEY와 config/company.json의 corp_code를 먼저 설정하세요.")
    output=[]
    for year in range(company["start_year"], pd.Timestamp.today().year+1):
        for code, label in company["report_codes"].items():
            rows=[] if args.demo else fetch(api_key, company["corp_code"], year, code)
            entry={"year":year,"report_code":code,"report_name":label,"currency":"KRW","source":"OpenDART fnlttSinglAcntAll"}
            for key, aliases in mapping.items(): entry[key], entry["currency"] = pick(rows,aliases)
            if args.demo: entry.update({"revenue":None,"operating_income":None,"net_income":None,"assets":None,"liabilities":None,"equity":None,"current_assets":None,"current_liabilities":None,"cash":None})
            output.append(ratios(entry))
    df=pd.DataFrame(output)
    target=ROOT/"docs"/"data"; target.mkdir(parents=True,exist_ok=True)
    df.to_csv(target/"financials.csv",index=False,encoding="utf-8-sig")
    (target/"manifest.json").write_text(json.dumps({"company":company["company_name"],"updated_at":pd.Timestamp.now(tz="Asia/Seoul").isoformat(),"records":len(df)},ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"Wrote {len(df)} rows to {target}")
if __name__ == "__main__": main()
