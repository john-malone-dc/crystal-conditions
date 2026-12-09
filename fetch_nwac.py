"""Scrape two NWAC Crystal station tables and append them to their CSVs:
- Green Valley -> data/nwac_hourly.csv (what the dashboard uses)
- Ski Area (wind, hourly precip) -> data/nwac_skiarea_hourly.csv (saved for later snowpack analysis)

`python fetch_nwac.py 30d` pulls 30 days instead of 7, to fill a gap."""
import io
import sys
from datetime import datetime

import pandas as pd
import requests

import config
import status

GREEN_VALLEY = {
    "url": config.NWAC_URL,
    "out": config.DATA / "nwac_hourly.csv",
    "columns": {
        "Time (PDT)": "time",
        "Temp°F6230'": "temp_6230",
        "Temp°F5940'": "temp_5940",
        "RH%6230'": "rh_6230",
        "24Snoin6230'": "snow24_6230",
        "SnoHtin6230'": "depth_6230",
        "24Snoin5940'": "snow24_5940",
        "SnoHtin5940'": "depth_5940",
    },
}
SKI_AREA = {
    "url": config.NWAC_SKI_URL,
    "out": config.DATA / "nwac_skiarea_hourly.csv",
    "columns": {
        "Time (PDT)": "time",
        "Temp°F6830'": "temp_6830",
        "Temp°F4540'": "temp_4540",
        "RH%6830'": "rh_6830",
        "RH%4540'": "rh_4540",
        "Minmph6830'": "wind_min_6830",
        "Spdmph6830'": "wind_avg_6830",
        "Gustmph6830'": "wind_gust_6830",
        "Dirdeg6830'": "wind_dir_6830",
        "Pcp1in4540'": "precip_1h_4540",
        "PcpSumin4540'": "precip_sum_4540",
        "24Snoin4540'": "snow24_4540",
        "SnoHtin4540'": "depth_4540",
    },
}


def parse_time(label, now):
    """Table times look like '10/29 12:00' with no year; assume the most recent past date."""
    t = datetime.strptime(f"{now.year}/{label}", "%Y/%m/%d %H:%M")
    if t > now:  # e.g. a '12/31' row read on Jan 2
        t = t.replace(year=now.year - 1)
    return t


def fetch(url, columns):
    r = requests.get(url, headers={"User-Agent": config.USER_AGENT}, timeout=config.TIMEOUT)
    r.raise_for_status()
    df = pd.read_html(io.StringIO(r.text))[0]
    # Header text varies slightly (e.g. "Time (PST)" in winter), so match on the start of each name
    rename = {}
    for col in df.columns:
        for src, dst in columns.items():
            if col.replace("PST", "PDT") == src:
                rename[col] = dst
    df = df.rename(columns=rename)[[c for c in columns.values() if c in rename.values()]]
    now = datetime.now()
    df["time"] = [parse_time(str(x), now) for x in df["time"]]
    for c in df.columns[1:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def save(station, period):
    new = fetch(station["url"].format(period=period), station["columns"])
    out = station["out"]
    if out.exists():
        old = pd.read_csv(out, parse_dates=["time"])
        new = pd.concat([old, new]).drop_duplicates("time", keep="last")
    new = new.sort_values("time")
    new.to_csv(out, index=False)
    print(f"NWAC {out.name}: {len(new)} hourly rows saved, latest {new['time'].max()}")


def main():
    config.DATA.mkdir(exist_ok=True)
    period = sys.argv[1] if len(sys.argv) > 1 else "7d"
    save(GREEN_VALLEY, period)
    status.mark("nwac")
    # The extra station must never break the dashboard's own data
    try:
        save(SKI_AREA, period)
        status.mark("nwac_skiarea")
    except Exception as e:
        print(f"NWAC ski area station failed: {e}")


if __name__ == "__main__":
    main()
