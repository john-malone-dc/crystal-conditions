"""Pull the current NWAC avalanche product for West Slopes South into data/avalanche_latest.json,
and add it to data/avalanche_history.csv (one row per published product) for later snowpack analysis."""
import json
from datetime import datetime

import pandas as pd
import requests

import config
import status

OUT = config.DATA / "avalanche_latest.json"
HISTORY = config.DATA / "avalanche_history.csv"


def history_row(p):
    """One flat row per product: danger by elevation for today and tomorrow, plus the avalanche problems
    as 'name|likelihood|size range' joined with ';' in NWAC's rank order."""
    row = {"id": p.get("id"), "published": p.get("published_time"), "expires": p.get("expires_time"),
           "product_type": p.get("product_type")}
    for d in p.get("danger") or []:
        suffix = "" if d.get("valid_day") == "current" else "_tomorrow"
        for elev in ("upper", "middle", "lower"):
            row[f"danger_{elev}{suffix}"] = d.get(elev)
    problems = sorted(p.get("forecast_avalanche_problems") or [], key=lambda q: q.get("rank") or 99)
    row["problems"] = ";".join(f"{q.get('name')}|{q.get('likelihood')}|{'-'.join(q.get('size') or [])}"
                               for q in problems)
    return row


def append_history(rows):
    columns = ["id", "published", "expires", "product_type",
               "danger_upper", "danger_middle", "danger_lower",
               "danger_upper_tomorrow", "danger_middle_tomorrow", "danger_lower_tomorrow", "problems"]
    df = pd.DataFrame(rows, columns=columns)
    if HISTORY.exists():
        df = pd.concat([pd.read_csv(HISTORY), df])
    # NWAC sometimes edits a forecast after publishing; keep the latest copy
    df = df.drop_duplicates("id", keep="last").sort_values("published")
    df.to_csv(HISTORY, index=False)
    return len(df)


def main():
    config.DATA.mkdir(exist_ok=True)
    params = {"type": "forecast", "center_id": "NWAC", "zone_id": config.AVY_ZONE_ID}
    r = requests.get(config.AVY_PRODUCT_API, params=params, headers={"User-Agent": config.USER_AGENT},
                     timeout=config.TIMEOUT)
    r.raise_for_status()
    p = r.json()
    out = {
        "fetched": datetime.now().isoformat(timespec="minutes"),
        "product_type": p.get("product_type"),  # "forecast" in season, "summary" off-season
        "published": p.get("published_time"),
        "expires": p.get("expires_time"),
        "danger": p.get("danger") or [],  # ratings only: NWAC's written forecast stays on their site
    }
    OUT.write_text(json.dumps(out, indent=1))
    status.mark("avalanche")
    print(f"Avalanche: {out['product_type']} published {out['published']}, valid until {out['expires']}")
    if p.get("id"):
        print(f"Avalanche history: {append_history([history_row(p)])} products saved")


if __name__ == "__main__":
    main()
