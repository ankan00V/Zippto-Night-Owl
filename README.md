# Zippto-Night-Owl

**Created and developed by Ankan Ghosh**

© 2026 Ankan Ghosh. All rights reserved.

This repository is published for portfolio review, educational
evaluation, and technical demonstration.

Viewing this project does not grant permission to:
- Claim this project or its implementation as your own.
- Reproduce or redistribute its source code without permission.
- Use substantial portions of the implementation in another
  project without authorization.

Original authorship and development history are documented
through this repository's Git commit history.

For permissions, contact the author.

# Zippto Night Owl: are late-night orders making or losing money?

**They lose money.** Each night order (midnight to 4 AM) loses ₹21.52, while each day order makes ₹97.17. Nights lost ₹6.32 lakh in their first eight weeks.

**What to do:** end free night delivery, stop nights in Gurugram and Hyderabad, and run Bengaluru and Mumbai on three night stores each instead of four, as a 4-week trial. If 90% of orders stay, that earns ₹2.17 lakh over eight weeks. If no customer switches store, it earns ₹0.52 lakh.

![The dashboard's opening view: margin per order by hour, with night hours below zero](docs/assets/dashboard.jpg)

| Read | |
|---|---|
| CFO memo, 1 page | [docs/cfo_memo.pdf](docs/cfo_memo.pdf) |
| Full report, 11 pages | [docs/zippto_night_owl_report.pdf](docs/zippto_night_owl_report.pdf) |
| Live dashboard | [zippto-nights.streamlit.app](https://zippto-nights.streamlit.app) |
| Answers to the 12 questions | [outputs/answers.md](outputs/answers.md) |

The dashboard runs on a free host that sleeps after 12 hours without a visitor. A [scheduled visit](.github/workflows/visit-dashboard.yml) opens it every four hours to keep it awake and to check that it still draws. If it ever shows a wake-up button, press it and wait about a minute.

## Where each part of the brief is

| Module | Report page | Code |
|---|---|---|
| M1 Data quality | 2 | [sql/01_clean.sql](sql/01_clean.sql), [sql/03_data_quality.sql](sql/03_data_quality.sql) |
| M2 Unit economics | 3, 7 and 8 | [sql/02_margin.sql](sql/02_margin.sql), [src/economics.py](src/economics.py) |
| M3 Twelve questions | 4 and 11 | [sql/questions](sql/questions) |
| M4 Experiment | 5 and 6 | [src/experiment.py](src/experiment.py) |
| M5 Dashboard | [Live](https://zippto-nights.streamlit.app) | [streamlit_app.py](streamlit_app.py), [app](app) |
| M6 CFO memo | 1 | [src/report.py](src/report.py) |
| M7 AI judgment | 10 | [checks](checks), [tests](tests) |
| Bonus: day orders, forecast, chat | 9 | [src/forecast.py](src/forecast.py), [src/ask.py](src/ask.py) |

## How margin is computed

```
margin = 22% × (GMV − discount) + delivery fee − rider cost for that hour − packaging − night store cost
```

A night store costs ₹2,300 a night whatever it sells, so that cost is split across the orders the store delivered that night. Refunds do not reduce margin, because the cost sheet has no line for them. The report shows what happens if they should.

## Run it

**Dashboard only.** The cleaned order file it needs is in the repo.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/streamlit run streamlit_app.py
```

**Everything, from the raw files.** Unzip the [competition dataset](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip) into `data/raw`, so that `data/raw/orders.csv` exists, then:

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python src/pipeline.py      # clean the data, compute margin, print the 12 answers
.venv/bin/python src/experiment.py    # experiment statistics
.venv/bin/python src/economics.py     # city and store scenarios
.venv/bin/python src/forecast.py      # four-week forecast
.venv/bin/python src/export_app.py    # files the dashboard and report read
.venv/bin/python src/report.py        # the two PDFs (needs Chrome or Chromium)
.venv/bin/pytest -q                   # data rules, dashboard pages, and report numbers against the queries
```

**Chat page.** It works without a key by matching words to measures and filters. With an `ANTHROPIC_API_KEY` in the environment or in Streamlit secrets, Claude reads the questions those rules cannot. Either way the query is built from a fixed list, never written by the model.

**Tests on GitHub.** Every push runs the [tests](.github/workflows/tests.yml). Those that need the raw files are skipped there, because the raw files are not in the repo.

## What is in the repo

The raw files are not included, because they are the organisers' to share. `data/app/orders.parquet` holds the cleaned orders behind the dashboard. It has order and customer numbers, but no names or contact details.

This project was built with AI help. Page 10 of the report says where it helped, how it was checked, and where it was wrong.
