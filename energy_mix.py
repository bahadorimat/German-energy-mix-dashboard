"""
German Energy Mix Dashboard
Matin Bahadori, 2026
"""

import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import requests
import time
import os


SOURCES = {
    "Solar":        1223,
    "Wind Onshore": 1225,
    "Biomass":      1226,
    "Hydro":        1227,
    "Lignite":      4067,
    "Hard Coal":    4068,
    "Natural Gas":  4069,
    "Other Conv.":  4071,
}

COLORS = {
    "Solar":        "#FFD600",
    "Wind Onshore": "#42A5F5",
    "Biomass":      "#66BB6A",
    "Hydro":        "#26C6DA",
    "Lignite":      "#8D6E63",
    "Hard Coal":    "#5D4037",
    "Natural Gas":  "#FF7043",
    "Other Conv.":  "#9E9E9E",
}

RENEWABLES = ["Solar", "Wind Onshore", "Biomass", "Hydro"]
FOSSILS    = ["Lignite", "Hard Coal", "Natural Gas", "Other Conv."]

INDEX_URL = "https://www.smard.de/app/chart_data/{id}/DE/index_quarterhour.json"
DATA_URL  = "https://www.smard.de/app/chart_data/{id}/DE/{id}_DE_quarterhour_{ts}.json"

RECENT_CUTOFF = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=180)


def get_recent_timestamps(source_id, weeks=13):
    url = INDEX_URL.format(id=source_id)
    r = requests.get(url, timeout=10)
    r.raise_for_status()
    timestamps = r.json().get("timestamps", [])
    return timestamps[-weeks:] if len(timestamps) >= weeks else timestamps


def fetch_source(source_id, weeks=13):
    try:
        timestamps = get_recent_timestamps(source_id, weeks)
        if not timestamps:
            return pd.Series(dtype=float)

        series_list = []
        for ts in timestamps:
            url = DATA_URL.format(id=source_id, ts=ts)
            r = requests.get(url, timeout=10)
            if r.status_code != 200:
                continue
            raw = r.json().get("series", [])
            if raw:
                df = pd.DataFrame(raw, columns=["timestamp", "value"])
                df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
                df = df.set_index("timestamp")["value"]
                series_list.append(df)
            time.sleep(0.1)

        if not series_list:
            return pd.Series(dtype=float)

        combined = pd.concat(series_list).sort_index()
        combined = combined[~combined.index.duplicated()]
        return combined

    except Exception as e:
        print(f"  Could not load: {e}")
        return pd.Series(dtype=float)


def load_all_sources():
    print("Fetching data from SMARD API (Bundesnetzagentur)...")
    frames = {}
    for name, sid in SOURCES.items():
        print(f"  {name}...")
        s = fetch_source(sid, weeks=13)
        if s.empty:
            print(f"    no data")
            continue

        # only keep sources with recent data
        if s.index[-1] < RECENT_CUTOFF:
            print(f"    skipped — data too old ({s.index[-1].date()})")
            continue

        frames[name] = s
        print(f"    {len(s)} pts, {s.index[0].date()} → {s.index[-1].date()}")
        time.sleep(0.2)

    if not frames:
        raise RuntimeError("No data loaded.")

    df = pd.DataFrame(frames)
    df.index = pd.to_datetime(df.index, utc=True)

    # use the overlap of all loaded sources
    start = max(s.index[0]  for s in frames.values())
    end   = min(s.index[-1] for s in frames.values())

    if start >= end:
        # fallback: just use last 90 days of whatever we have
        print("  Warning: no common overlap found, using last 90 days of available data")
        df = df.resample("D").mean().dropna(how="all").tail(90)
    else:
        df = df.loc[start:end]
        df = df.resample("D").mean().dropna(how="all").tail(90)

    # convert index to timezone-naive for matplotlib compatibility
    df.index = df.index.tz_localize(None)

    print(f"\nLoaded {len(df)} days of data.\n")
    return df


def setup_ax(ax, fig):
    fig.patch.set_facecolor("#111111")
    ax.set_facecolor("#111111")
    ax.tick_params(colors="#bbbbbb")
    ax.xaxis.label.set_color("#bbbbbb")
    ax.yaxis.label.set_color("#bbbbbb")
    for spine in ax.spines.values():
        spine.set_edgecolor("#2a2a2a")
    ax.grid(color="#1e1e1e", linestyle="--", linewidth=0.7)


def plot_energy_mix_over_time(df):
    fig, ax = plt.subplots(figsize=(13, 6))
    setup_ax(ax, fig)

    available = [s for s in SOURCES if s in df.columns]
    bottom = np.zeros(len(df))

    for source in available:
        values = df[source].fillna(0).values.astype(float)
        ax.fill_between(df.index, bottom, bottom + values,
                        alpha=0.85, color=COLORS[source], label=source)
        bottom += values

    ax.set_title("German Electricity Generation — Last 90 Days", color="white", fontsize=14, pad=12)
    ax.set_xlabel("Date")
    ax.set_ylabel("Average Generation (MWh)")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(interval=2))
    plt.xticks(rotation=30)
    ax.legend(frameon=False, labelcolor="white", fontsize=9, loc="upper left", ncol=2)
    plt.tight_layout()
    os.makedirs("output", exist_ok=True)
    plt.savefig("output/01_energy_mix.png", dpi=150, bbox_inches="tight")
    plt.show()
    plt.close()


def plot_renewables_vs_fossil(df):
    available_r = [s for s in RENEWABLES if s in df.columns]
    available_f = [s for s in FOSSILS   if s in df.columns]

    if not available_r or not available_f:
        print("Skipping — missing renewable or fossil data.")
        return

    renewable_share = df[available_r].sum(axis=1)
    fossil_share    = df[available_f].sum(axis=1)
    total           = renewable_share + fossil_share

    r_pct = (renewable_share / total * 100).rolling(7).mean()
    f_pct = (fossil_share    / total * 100).rolling(7).mean()

    fig, ax = plt.subplots(figsize=(12, 5))
    setup_ax(ax, fig)

    ax.plot(df.index, r_pct, color="#66BB6A", linewidth=2.2, label="Renewables (%)")
    ax.plot(df.index, f_pct, color="#EF5350", linewidth=2.2, label="Fossil (%)")
    ax.fill_between(df.index, r_pct.fillna(0), alpha=0.1, color="#66BB6A")
    ax.fill_between(df.index, f_pct.fillna(0), alpha=0.1, color="#EF5350")
    ax.axhline(50, color="#ffffff", linewidth=0.7, linestyle="--", alpha=0.35)

    ax.set_title("Renewables vs. Fossil Share (7-day rolling avg)", color="white", fontsize=14, pad=12)
    ax.set_xlabel("Date")
    ax.set_ylabel("Share of total generation (%)")
    ax.set_ylim(0, 100)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(interval=2))
    plt.xticks(rotation=30)
    ax.legend(frameon=False, labelcolor="white", fontsize=11)
    plt.tight_layout()
    plt.savefig("output/02_renewables_vs_fossil.png", dpi=150, bbox_inches="tight")
    plt.show()
    plt.close()


def plot_average_pie(df):
    available = [s for s in SOURCES if s in df.columns]
    avg = df[available].mean()
    avg = avg[avg > 0].dropna()

    fig, ax = plt.subplots(figsize=(8, 8))
    fig.patch.set_facecolor("#111111")

    wedge_colors = [COLORS[s] for s in avg.index]
    wedges, texts, autotexts = ax.pie(
        avg.values.astype(float),
        labels=avg.index,
        colors=wedge_colors,
        autopct="%1.1f%%",
        startangle=140,
        pctdistance=0.82,
        wedgeprops={"edgecolor": "#111111", "linewidth": 1.5}
    )
    for t in texts:
        t.set_color("white")
        t.set_fontsize(10)
    for at in autotexts:
        at.set_color("white")
        at.set_fontsize(9)

    ax.set_title("Average Energy Mix — Last 90 Days", color="white", fontsize=14, pad=16)
    plt.tight_layout()
    plt.savefig("output/03_energy_pie.png", dpi=150, bbox_inches="tight")
    plt.show()
    plt.close()


def plot_top_renewable_days(df):
    available_r = [s for s in RENEWABLES if s in df.columns]
    available_f = [s for s in FOSSILS   if s in df.columns]

    if not available_r or not available_f:
        print("Skipping — missing data.")
        return

    renewable = df[available_r].sum(axis=1)
    total     = renewable + df[available_f].sum(axis=1)
    pct       = (renewable / total * 100).dropna().sort_values(ascending=False)
    top10     = pct.head(10)

    fig, ax = plt.subplots(figsize=(10, 5))
    setup_ax(ax, fig)

    bar_dates = [d.strftime("%b %d") for d in top10.index]
    bars = ax.bar(bar_dates, top10.values.astype(float), color="#42A5F5", width=0.55)

    for bar, val in zip(bars, top10.values):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 0.5,
                f"{val:.1f}%", ha="center", color="white", fontsize=9)

    ax.set_title("Top 10 Days by Renewable Share", color="white", fontsize=14, pad=12)
    ax.set_ylabel("Renewable share (%)")
    ax.set_ylim(0, 110)
    plt.xticks(rotation=30, color="#bbbbbb")
    plt.tight_layout()
    plt.savefig("output/04_top_renewable_days.png", dpi=150, bbox_inches="tight")
    plt.show()
    plt.close()


def print_summary(df):
    available_r = [s for s in RENEWABLES if s in df.columns]
    available_f = [s for s in FOSSILS   if s in df.columns]

    print("=== Summary ===")
    print(f"Sources loaded: {list(df.columns)}")

    if available_r and available_f:
        renewable = df[available_r].sum(axis=1)
        total     = renewable + df[available_f].sum(axis=1)
        avg_share = (renewable / total * 100).mean()
        print(f"Avg renewable share: {avg_share:.1f}%")
        print(f"Avg fossil share:    {100 - avg_share:.1f}%")

    print(f"\nAverage generation by source (MWh):")
    print(df.mean().round(1).to_string())


if __name__ == "__main__":
    df = load_all_sources()

    plot_energy_mix_over_time(df)
    plot_renewables_vs_fossil(df)
    plot_average_pie(df)
    plot_top_renewable_days(df)

    print_summary(df)
