import sys
from pathlib import Path
from types import SimpleNamespace
import duckdb
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ask import MAX_CHARS, ClaudeReply, Spec, clean, parse_claude, parse_rules, refusal, to_sql

CASES = {
    "Which city loses the most money at night?": dict(metric="total_margin", group_by=["city"], daypart="night"),
    "margin per order day vs night": dict(metric="margin_per_order", group_by=["daypart"], daypart=None),
    "Night orders by week for free delivery vs control": dict(metric="orders", group_by=["week", "experiment_group"], daypart="night"),
    "What is the on-time rate in Bangalore?": dict(metric="on_time", cities=["Bengaluru"]),
    "AOV in Mumbai and Gurgaon": dict(metric="aov", group_by=["city"], cities=["Mumbai", "Gurugram"]),
    "refund rate by hour": dict(metric="refund_rate", group_by=["hr"]),
    "net GMV by city in weeks 9 to 12": dict(metric="net_gmv", group_by=["city"], week_from=9, week_to=12),
    "How many orders were there before launch?": dict(metric="orders", week_from=1, week_to=8),
    "Which store has the worst margin at night?": dict(metric="margin_per_order", group_by=["store_id"], daypart="night"),
    "repeat rate at night": dict(metric="repeat_rate", daypart="night"),
    "orders at 2 am in Hyderabad": dict(metric="orders", hours=[2], cities=["Hyderabad"]),
    # Each of these once dropped a word that changes the answer
    "What city loses the most money at night?": dict(metric="total_margin", group_by=["city"], daypart="night"),
    "Compare cities on AOV": dict(metric="aov", group_by=["city"]),
    "Orders after week 12": dict(week_from=13, week_to=16),
    "Orders since week 12": dict(week_from=12, week_to=16),
    "orders up to week 4": dict(week_from=1, week_to=4),
    "night orders last week": dict(week_from=16, week_to=16),
    "night orders in the first week": dict(week_from=9, week_to=9),
    "night orders in week 9 and week 16": dict(weeks=[9, 16], group_by=["week"]),
    "orders per day": dict(metric="orders", per_date=True, daypart=None),
    "orders per night": dict(metric="orders", per_date=True, daypart="night"),
    "Average GMV per order": dict(metric="aov"),
    "total discount at night": dict(metric="total_discount", daypart="night"),
    "Number of refunds": dict(metric="refund_count"),
    "orders by city and week": dict(metric="orders", group_by=["week", "city"]),
    "How much money do we lose at night?": dict(metric="total_margin", daypart="night"),
    "How much do we lose per night order?": dict(metric="margin_per_order", daypart="night"),
    "orders from free delivery users": dict(metric="orders", experiment_group="free_delivery"),
    "orders from 10 pm to 2 am": dict(hours=[22, 23, 0, 1]),
}
# The business questions in the organisers' own words. Questions 10, 11 and 12 need raw rows or experiment statistics.
BRIEF = {
    "How many delivered orders are there after cleaning (all 16 weeks)?": [316981],
    "What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.": [32123771.74, 29164027.49, 17017372.66, 16815852.52],
    "What share of orders since launch are night orders (%)?": [16.89],
    "What is the average order value (GMV) of night orders and of day orders since launch?": [575.30, 475.08],
    "What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?": [80.31, 66.58],
    "What is the contribution margin per order for night and for day orders since launch (net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders)?": [97.17, -21.52],
    "Which city has the most negative contribution margin per night order?": [-1.77, -9.41, -50.65, -52.14],
    "What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more?": [85.72],
    "What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?": [2.72, 1.81],
}


@pytest.fixture(scope="session")
def con():
    c = duckdb.connect()
    c.execute(f"CREATE VIEW orders AS SELECT * FROM '{ROOT}/data/app/orders.parquet'")
    return c


@pytest.mark.parametrize("q", CASES)
def test_question_becomes_expected_spec(q, con):
    s, unknown = parse_rules(q)
    assert not unknown
    for k, v in CASES[q].items():
        assert getattr(s, k) == v, (q, k, s)
    assert con.execute(to_sql(s)).fetchall()


@pytest.mark.parametrize("q", BRIEF)
def test_brief_question_gets_the_right_number(q, con):
    s, unknown = parse_rules(q)
    assert not unknown
    rows = con.execute(to_sql(s)).fetchall()
    assert [r[len(s.group_by)] for r in rows] == pytest.approx(BRIEF[q], abs=.02)


@pytest.mark.parametrize("q", ["Will it rain tomorrow?", "Why do nights lose money?", "night orders next month", "Orders not at night", "orders excluding Mumbai",
                               "How many duplicate order rows did you remove?", "How many raw rows have timestamps stamped in UTC?",
                               "How many night orders per assigned user did each group place, and what is the lift?"])
def test_refused_with_a_reason(q):
    assert parse_rules(q)[0] is None and refusal(q)[0]


@pytest.mark.parametrize("q", ["who is the CEO", "Mumbai", "orders in week 20"])
def test_unanswerable_gives_no_number(q):
    assert parse_rules(q)[0] is None


@pytest.mark.parametrize("q", ["margin by rider at night", "late orders in Mumbai", "Orders and GMV by city", "GMV and orders by city", "AOV above 500", "average orders in Mumbai",
                               "how many stores lose money at night", "which day has the most orders", "share of orders by city", "orders with promo NIGHT15"])
def test_unused_words_are_reported(q):
    assert parse_rules(q)[1]


def test_ask_matches_answer_table(con):
    v = lambda q: con.execute(to_sql(parse_rules(q)[0])).fetchall()
    assert round(dict((r[0], r[1]) for r in v("margin per order day vs night"))["night"], 2) == -21.52
    assert round(v("repeat rate at night")[0][0], 2) == 85.72
    assert v("Which city has the worst margin per night order?")[-1][0] == "Hyderabad"


def test_claude_reply_is_constrained():
    fake = lambda reply, stop="end_turn": SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(
        parse=lambda **k: SimpleNamespace(stop_reason=stop, parsed_output=reply))))
    ok = ClaudeReply(supported=True, spec=Spec(metric="aov", group_by=["city"]))
    assert parse_claude("x", "k", fake(ok)).metric == "aov"
    assert parse_claude("x", "k", fake(ClaudeReply(supported=False, spec=None))) is None
    assert parse_claude("x", "k", fake(ClaudeReply(supported=True, spec=Spec(metric="aov", hours=[99])))) is None
    with pytest.raises(RuntimeError):
        parse_claude("x", "k", fake(None, "refusal"))
    with pytest.raises(Exception):
        Spec(metric="aov; DROP TABLE orders")


def test_long_input_is_cut_before_parsing():
    assert len(clean("net revenue after discounts " * 5000)) <= MAX_CHARS + 2
