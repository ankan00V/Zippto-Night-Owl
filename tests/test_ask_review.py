"""Questions that reviewers used to break the chat. Each expected number comes from its own direct query, not from ask.py."""
import csv
import sys
from pathlib import Path
import duckdb
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ask import parse_rules, refusal, to_sql

con = duckdb.connect()
con.execute(f"CREATE VIEW orders AS SELECT * FROM '{ROOT}/data/app/orders.parquet'")
W = "week >= 9 AND "
N = W + "daypart = 'night'"
M, C = "sum(margin)", "count(*)"
ANSWERED = "answered without a warning"  # a split, where the parts are checked by the number tests above it
WARNED = "warned or refused"  # the page cannot answer this, so it must say so


def one(value, where):
    return float(con.execute(f"SELECT {value} FROM orders WHERE {where}").fetchall()[0][0])


QUESTIONS = [
    ("How much does Mumbai lose at night?", one(M,N+" AND city='Mumbai'")),
    ("How much did Hyderabad lose at night?", one(M,N+" AND city='Hyderabad'")),
    ("How much money does Bengaluru make at night?", one(M,N+" AND city='Bengaluru'")),
    ("How much do night orders lose?", one(M,N)),
    ("How much did night orders lose in Gurugram?", one(M,N+" AND city='Gurugram'")),
    ("How much did free delivery lose at night?", one(M,N+" AND experiment_group='free_delivery'")),
    ("How much did Gurugram lose in week 16 at night?", one(M,"week=16 AND daypart='night' AND city='Gurugram'")),
    ("How much GMV did we make at night?", one("sum(gmv)",N)),
    ("How many orders do we get each night?", one(C,N)/56),
    ("How many orders does Mumbai get per night?", one(C,N+" AND city='Mumbai'")/56),
    ("How many orders does each store get per night?", one(C,N+" AND store_id='SBEN01'")/56),
    ("orders by city per night",one(C,N+" AND city='Bengaluru'")/56),
    ("How much do we lose per night?", one(M,N)/56),
    ("profit per night",one(M,N)/56),
    ("GMV per night",one("sum(gmv)",N)/56),
    ("average GMV per night",one("sum(gmv)",N)/56),
    ("customers per night", WARNED),
    ("How many night orders do we get a day?", one(C,N)/56),
    ("Which night had the most orders?",  WARNED),
    ("How many customers order at night?", one("count(DISTINCT customer_no)",N)),
    ("How many people order at night?", one("count(DISTINCT customer_no)",N)),
    ("How many customers placed orders at night?", one("count(DISTINCT customer_no)",N)),
    ("orders and customers by city", WARNED),
    ("AOV and customers by city", WARNED),
    ("How many customers order at night and during the day?", ANSWERED),
    ("top customers by GMV", WARNED),
    ("GMV by customers", WARNED),
    ("Which customers order the most at night?",  WARNED),
    ("Which night store has the worst margin?", one("avg(margin)",N+" AND store_id='SBEN01'")),
    ("Which night stores lose money?", one("avg(margin)",N+" AND store_id='SBEN01'")),
    ("margin by night store",one("avg(margin)",N+" AND store_id='SBEN01'")),
    ("How much did night stores lose in Hyderabad?", ANSWERED),
    ("on-time rate by night store",ANSWERED),
    ("What is the GMV of night stores?", ANSWERED),
    ("orders at 1 am and 2 am",ANSWERED),
    ("margin at 1 am and 3 am",ANSWERED),
    ("on-time at 9 am and 9 pm",ANSWERED),
    ("orders from 11 to 2 pm",one(C,W+"hr IN (11,12,13)")),
    ("orders from 10 to 12 pm",one(C,W+"hr IN (10,11)")),
    ("orders between 11 and 1 pm",one(C,W+"hr IN (11,12)")),
    ("orders from 10 to 1 am",one(C,W+"hr IN (22,23,0)")),
    ("GMV before launch vs after launch",ANSWERED),
    ("day orders before launch compared to after launch",ANSWERED),
    ("on-time rate since launch vs before launch",ANSWERED),
    ("night orders in weeks 9-12 vs weeks 13-16", WARNED),
    ("night orders in weeks 9 to 12 and weeks 15 to 16", WARNED),
    ("orders in week 9 and orders in week 16", WARNED),
    ("week 10 orders vs week 11 orders", WARNED),
    ("What percentage of night orders are in Mumbai?",  WARNED),
    ("What percentage of night orders are from the control group?",  WARNED),
    ("What share of night orders are free delivery?",  WARNED),
    ("What percentage of night orders are in week 9?",  WARNED),
    ("What share of night orders are at 2 am?",  WARNED),
    ("What percentage of orders are at night?", 100*one(C,N)/one(C,"week>=9")),
    ("night share of orders in Mumbai",100*one(C,N+" AND city='Mumbai'")/one(C,W+"city='Mumbai'")),
    ("What percentage of orders were refunded?", 100*one("avg((refund_gmv>0)::INT)","week>=9")),
    ("What percentage of night orders are refunded?", 100*one("avg((refund_gmv>0)::INT)",N)),
    ("How much did we refund at night?", one("sum(refund_gmv)",N)),
    ("How much money was refunded at night?", one("sum(refund_gmv)",N)),
    ("Which city has the most refunds?", one("sum((refund_gmv>0)::INT)",W+"city='Bengaluru'")),
    ("average refund per order at night", WARNED),
    ("how many orders had free delivery",one(C,N+" AND experiment_group='free_delivery'")),
    ("Does free delivery lose money?", one("avg(margin)",N+" AND experiment_group='free_delivery'")),
    ("free delivery orders by week",one(C,"week=9 AND daypart='night' AND experiment_group='free_delivery'")),
    ("GMV and total orders by city", WARNED),
    ("GMV, orders by city", WARNED),
    ("GMV with orders by city", WARNED),
    ("night GMV and night orders by city", WARNED),
    ("Orders and GMV by city", WARNED),
    ("How much discount did we give at night?", one("sum(discount)",N)),
    ("How much did the control group lose at night?", one(M,N+" AND experiment_group='control'")),
    ("How much did free delivery orders lose at night?", one(M,N+" AND experiment_group='free_delivery'")),
    ("night loss per week",one(M,"week=9 AND daypart='night'")),
    ("overall margin per order at night",one("avg(margin)",N)),
    ("total margin per order at night",one("avg(margin)",N)),
    ("overall refund rate",100*one("sum(refund_gmv)/sum(gmv)","week>=9")),
    ("orders in the first 8 weeks",one(C,"week<=8")),
    ("orders through week 12 since launch",one(C,"week BETWEEN 9 AND 12")),
    ("How many paying customers do we have?",  WARNED),
    ("Are late-night orders making or losing money?", one("avg(margin)",N)),
    ("Is AOV higher at night than during the day?", ANSWERED),
    ("difference in AOV between day and night",ANSWERED),
    ("Which week had the fewest night orders?", ANSWERED),
    ("Which city generates the most GMV?", ANSWERED),
    ("Which city gets the most night orders?", ANSWERED),
    ("Which city has the largest night loss?", ANSWERED),
    ("How long does delivery take at night?", one("avg(delivered_minutes)",N)),
    ("orders late at night",one(C,N)),
    ("night-time AOV",one("avg(gmv)",N)),
    ("average basket size at night vs day",ANSWERED),
    ("overall on-time rate",100*one("avg(on_time::INT)","week>=9")),
    ("Do night customers come back?", ANSWERED),
    ("What fraction of orders come at night",100*one(C,N)/one(C,"week>=9")),
    ("Are any stores profitable at night?", ANSWERED),
    ("How many deliveries at night?", one(C,N)),
    ("deliveries by city",ANSWERED),
    ("What is our revenue?",  WARNED),
    ("busiest hour at night",ANSWERED),
    ("busiest city at night",ANSWERED),
    ("Which city is fastest at night?", ANSWERED),
    ("Which promo code is used most?", ANSWERED),
    ("Can you explain margin by city?", ANSWERED),
    ("Compare margin with and without free delivery",ANSWERED),
    ("Is on-time rate better at night?", ANSWERED),
    ("Is on-time worse in Mumbai?", ANSWERED),
    ("Is the refund rate higher at night?", ANSWERED),
    ("What is the refund rate (refunded GMV as % of GMV) for night and for day orders?", ANSWERED),
    # Found while fixing the ones above
    ("how much do we earn on a day order?", one("avg(margin)", W + "daypart='day'")),
    ("does Hyderabad lose more than Gurugram at night", one(M, N + " AND city='Gurugram'")),
    ("Which city loses the most money at night?", one(M, N + " AND city='Gurugram'")),
    ("which hour is busiest at night", one(C, W + "hr=0")),
    ("orders with a discount", WARNED),
    ("busiest night", WARNED),
    ("GMV per customer", WARNED),
]


@pytest.mark.parametrize("q, expected", QUESTIONS, ids=[q for q, _ in QUESTIONS])
def test_never_confidently_wrong(q, expected):
    spec, unused = (None, []) if refusal(q) else parse_rules(q)
    confident = spec is not None and not unused
    assert confident == (expected != WARNED), (spec, unused)
    if isinstance(expected, float):
        values = [r[len(spec.group_by)] for r in con.execute(to_sql(spec)).fetchall()]
        assert any(v == pytest.approx(expected, rel=1e-6) for v in values), (spec, values)


# 254 more from the last reviewer, each with its own query. No query means the page must say it cannot answer.
with open(ROOT / "tests/ask_questions.csv", newline="") as f:
    MORE = [(r["question"], r["expected_sql"]) for r in csv.DictReader(f)]


@pytest.mark.parametrize("q, sql", MORE, ids=[q for q, _ in MORE])
def test_matches_the_reviewers_query(q, sql):
    spec, unused = (None, []) if refusal(q) else parse_rules(q)
    if not sql:
        assert spec is None or unused, spec
        return
    assert spec is not None and not unused, unused
    got = sorted(float(r[len(spec.group_by)]) for r in con.execute(to_sql(spec)).fetchall())
    assert got == pytest.approx(sorted(float(r[0]) for r in con.execute(sql).fetchall()), rel=1e-5)
