# German Energy Mix Dashboard

I built this to get a real picture of how Germany generates its electricity day to day — not from reports or articles, but directly from the grid operator's own data. The SMARD platform (Bundesnetzagentur) publishes live generation data for every energy source, and it turns out the numbers tell a more nuanced story than the headlines suggest. Renewables averaged around 30% of the mix between February and May 2026, with the best day hitting 42.6% on March 15.

Data source: [SMARD — Bundesnetzagentur](https://www.smard.de)

---

## What it shows

- Daily electricity generation stacked by source over the last 90 days
- Renewables vs. fossil share over time (7-day rolling average)
- Average energy mix breakdown as a pie chart
- Top 10 days with the highest renewable share

---

## How to run it

```bash
pip install pandas matplotlib numpy requests
python energy_mix.py
```

Data is fetched automatically from the SMARD API at runtime. Charts are saved to an `output/` folder.

---

## Sources tracked

| Renewable | Fossil |
|-----------|--------|
| Solar | Lignite |
| Wind Onshore | Hard Coal |
| Biomass | Natural Gas |
| Hydro | Other Conventional |

---

## Project structure

```
german-energy-mix-dashboard/
├── energy_mix.py
├── requirements.txt
├── README.md
└── output/
    ├── 01_energy_mix.png
    ├── 02_renewables_vs_fossil.png
    ├── 03_energy_pie.png
    └── 04_top_renewable_days.png
```

---

Matin Bahadori
M.Sc. Umwelttechnik — BTU Cottbus-Senftenberg
