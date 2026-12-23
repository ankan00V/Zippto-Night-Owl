"""Invariants the cleaned data must satisfy. Run: pytest -q"""
import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pipeline import build


@pytest.fixture(scope="session")
def con():
    return build(":memory:")


def one(con, q):
    return con.execute(q).fetchall()[0][0]


ZERO = {
    "every raw city maps": "SELECT count(*) FROM typed_orders WHERE city IS NULL",
    "city agrees with the store's city": "SELECT count(*) FROM typed_orders t JOIN stores s USING (store_id) WHERE t.city IS DISTINCT FROM s.city",
    "Z suffix and legacy_pos mean the same rows": "SELECT count(*) FROM typed_orders WHERE is_utc <> (source_system = 'legacy_pos')",
    "duplicate copies agree on every business field": """SELECT count(*) FROM (SELECT order_id FROM typed_orders GROUP BY order_id
        HAVING count(DISTINCT (customer_id, store_id, rider_id, city, ts_ist, status, gmv, discount, delivery_fee,
        coalesce(promo_code,''), promised_minutes, coalesce(delivered_minutes,-1), is_test)) > 1)""",
    "order_id unique after cleaning": "SELECT count(*) - count(DISTINCT order_id) FROM clean_orders",
    "every refund finds its delivered order": "SELECT count(*) FROM refunds r LEFT JOIN clean_orders o USING (order_id) WHERE o.order_id IS NULL",
    "no refund exceeds its order": "SELECT count(*) FROM clean_orders WHERE refund_gmv > gmv",
    "test flag, id prefix and QA customer agree": "SELECT count(*) FROM typed_orders WHERE is_test <> (customer_id = 'C_TEST_QA') OR is_test <> (order_id LIKE 'T%')",
    "no night orders before launch": "SELECT count(*) FROM clean_orders WHERE daypart = 'night' AND NOT since_launch",
    "night orders only from night-enabled stores": "SELECT count(*) FROM clean_orders JOIN stores USING (store_id) WHERE daypart = 'night' AND NOT night_enabled",
    "nobody orders at 04:00-06:00": "SELECT count(*) FROM clean_orders WHERE hr IN (4, 5)",
    "every customer is assigned to a group": "SELECT count(*) FROM clean_orders WHERE experiment_group IS NULL",
    "night fee follows assignment": "SELECT count(*) FROM clean_orders WHERE daypart = 'night' AND delivery_fee <> CASE experiment_group WHEN 'control' THEN 25 ELSE 0 END",
    "dates stay inside the 16 weeks": "SELECT count(*) FROM clean_orders WHERE week NOT BETWEEN 1 AND 16",
}


@pytest.mark.parametrize("name", ZERO)
def test_zero_violations(con, name):
    assert one(con, ZERO[name]) == 0, name


def test_waterfall_reconciles(con):
    rows = con.sql("SELECT rows_after, change FROM dq_waterfall ORDER BY step").fetchall()
    for (before, _), (after, change) in zip(rows, rows[1:]):
        assert before + change == after


def test_row_level_margin_equals_totals(con):
    """Order-level allocation of store cost must add back to 16 stores x 56 nights x Rs 2,300."""
    assert one(con, "SELECT count(*) FROM store_nights") == 16 * 56
    assert one(con, "SELECT sum(store_cost) FROM fct_orders") == pytest.approx(16 * 56 * 2300)


def test_converted_clock_matches_native_ist(con):
    """If UTC conversion is right, both systems show the same hour-of-day profile."""
    d = con.sql("""SELECT hr, count(*) FILTER (source_system='app') a, count(*) FILTER (source_system='legacy_pos') b
                   FROM clean_orders WHERE since_launch GROUP BY hr""").df()
    assert (d.a / d.a.sum() - d.b / d.b.sum()).abs().max() < 0.005


def test_detectable_lift(con):
    """The report says how small a lift one week could show. Recompute it from the orders, counting users with none as zero."""
    import json
    x = json.loads((Path(__file__).resolve().parents[1] / "outputs/experiment.json").read_text())
    n1, n0 = x["users"]["free"], x["users"]["control"]
    for key, weeks in (("one_week", "week = 16"), ("two_weeks", "week >= 15"), ("eight_weeks", "week >= 9")):
        s, s2 = con.execute(f"""SELECT sum(k), sum(k * k) FROM (SELECT count(*) AS k FROM fct_orders
            WHERE daypart = 'night' AND experiment_group = 'control' AND {weeks} GROUP BY customer_id)""").fetchall()[0]
        mean, var = s / n0, (s2 - s * s / n0) / (n0 - 1)
        assert x["detectable_lift"][key] == pytest.approx(100 * 2.80159 * (var * (1 / n1 + 1 / n0)) ** .5 / mean, rel=1e-4)


def test_lift_by_city(con):
    """Recompute each city's lift and break-even from the orders, counting users with none as zero."""
    import json
    x = json.loads((Path(__file__).resolve().parents[1] / "outputs/experiment.json").read_text())
    assert len(x["by_city"]) == 4
    for r in x["by_city"]:
        got = {}
        for g in ("free_delivery", "control"):
            users = con.execute("SELECT count(*) FROM assignment JOIN customers USING (customer_id) WHERE city = ? AND experiment_group = ?", [r["city"], g]).fetchall()[0][0]
            n, m = con.execute("""SELECT count(*), avg(margin_before_store) FROM fct_orders o JOIN customers c USING (customer_id)
                WHERE daypart = 'night' AND c.city = ? AND o.experiment_group = ?""", [r["city"], g]).fetchall()[0]
            got[g] = (n / users, float(m))
        (f, mf), (c, mc) = got["free_delivery"], got["control"]
        assert r["lift"] == pytest.approx(100 * (f / c - 1))
        assert r["breakeven_lift"] == pytest.approx(100 * (mc / mf - 1))
        assert r["lift_hi"] < r["breakeven_lift"]
