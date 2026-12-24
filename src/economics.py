# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

"""Break-even volumes, decision scenarios, margin sensitivity and habit evidence."""
import json
import duckdb
import numpy as np
from experiment import USER_SQL, diff
from pipeline import DB, ROOT

NIGHTS, STORE_COST, FEE = 56, 2300.0, 25.0


def main():
    con = duckdb.connect(str(DB), read_only=True)
    q = lambda s: con.sql(s).df()
    res = {}

    # Volume and margin per city if everyone paid the Rs 25 fee: control-group behaviour scaled to all users.
    u = q(USER_SQL)
    rng = np.random.default_rng(28)
    rows, draws = [], {}
    for city, g in u.groupby("city"):
        c, n_all = g[~g.t], len(g)
        o, m = c.night_orders.values.astype(float), c.night_margin.values
        cost = 4 * NIGHTS * STORE_COST
        orders, before = o.mean() * n_all, m.mean() * n_all
        d = np.array([m[rng.integers(0, len(m), len(m))].mean() for _ in range(2000)]) * n_all
        draws[city] = d
        rows.append(dict(city=city, orders=orders, orders_per_store_night=orders / (4 * NIGHTS),
                         margin_before_store_per_order=before / orders, margin_total=before - cost,
                         lo=np.percentile(d, 2.5) - cost, hi=np.percentile(d, 97.5) - cost,
                         p_positive=float((d > cost).mean()),
                         breakeven_orders=STORE_COST / (before / orders),
                         breakeven_fee=FEE + (cost - before) / orders,
                         margin_two_stores=before - cost / 2,
                         retention_needed_two_stores=100 * cost / 2 / before))
    res["fee_for_all"] = sorted(rows, key=lambda r: -r["orders_per_store_night"])
    by = {r["city"]: r for r in rows}
    actual = con.execute("SELECT city, sum(margin), count(*) FROM fct_orders WHERE daypart='night' GROUP BY 1").fetchall()
    res["actual_total"] = sum(float(r[1]) for r in actual)
    res["actual_by_city"] = {r[0]: float(r[1]) for r in actual}
    def scen(name, cities):
        cost = 4 * NIGHTS * STORE_COST * len(cities)
        d = sum(draws[c] for c in cities) - cost
        return dict(name=name, margin=sum(by[c]["margin_total"] for c in cities),
                    lo=np.percentile(d, 2.5), hi=np.percentile(d, 97.5), p_positive=float((d > 0).mean()),
                    orders=sum(by[c]["orders"] for c in cities))
    res["scenarios"] = [
        dict(name="As run: half the users get free delivery, 4 cities", margin=res["actual_total"], orders=sum(r[2] for r in actual)),
        scen("Rs 25 fee for everyone, 4 cities", list(by)),
        scen("Rs 25 fee for everyone, Bengaluru and Mumbai", ["Bengaluru", "Mumbai"])]

    # Recommended plan: Rs 25 for everyone, Bengaluru and Mumbai only, three night stores each instead of four.
    # `keep` is the share of demand that survives closing one store. 75% means no displaced order moves.
    extra = {r[0]: (float(r[1]), float(r[2])) for r in con.execute("""SELECT city, avg(discount), avg(refund_gmv)
              FROM fct_orders WHERE daypart='night' AND experiment_group='control' GROUP BY 1""").fetchall()}
    BASES = {"Cost sheet": (0, 0), "Cost sheet, refunded goods lose their margin": (0, .22),
             "Zippto pays promo discounts in full": (.78, 0), "Discounts in full, refunds a total loss": (.78, 1)}
    def plan(cities, stores, keep=1.0, basis="Cost sheet"):
        kd, kr = BASES[basis]
        t = 0
        for c in cities:
            b = by[c]
            before = b["margin_before_store_per_order"] - kd * extra[c][0] - kr * extra[c][1]
            t += b["orders"] * keep * before - stores * NIGHTS * STORE_COST
        return t
    BM, GH = ["Bengaluru", "Mumbai"], ["Gurugram", "Hyderabad"]
    b_all = sum(draws[c] for c in BM)
    cost3 = 6 * NIGHTS * STORE_COST
    res["plan3"] = dict(
        by_keep=[dict(keep=k, margin=plan(BM, 3, k), lo=np.percentile(b_all * k, 2.5) - cost3, hi=np.percentile(b_all * k, 97.5) - cost3)
                 for k in (1.0, .9, .75)],
        breakeven_keep=100 * cost3 / sum(by[c]["orders"] * by[c]["margin_before_store_per_order"] for c in BM),
        per_store_night={c: by[c]["orders"] / (3 * NIGHTS) for c in BM},
        by_city={c: plan([c], 3) for c in BM})
    # Every number of stores, for each pair of cities. keep = stores / 4 means no displaced order moves to another store.
    n_act = {r[0]: r[2] for r in actual}
    pre = lambda g: sum(by[c]["orders"] * by[c]["margin_before_store_per_order"] for c in g)
    res["options"] = [dict(cities=g, stores=n, none_move=plan(g, n, n / 4), keep90=plan(g, n, .9) if n < 4 else None, all_move=plan(g, n),
                           breakeven_keep=100 * len(g) * n * NIGHTS * STORE_COST / pre(g),
                           breakeven_load={c: STORE_COST / by[c]["margin_before_store_per_order"] for c in g},
                           load90={c: .9 * by[c]["orders"] / (n * NIGHTS) for c in g} if n < 4 else None)
                      for g in (BM, GH) for n in (4, 3, 2, 1)]
    res["plan3"]["beats_four_above"] = 100 * (1 - 2 * NIGHTS * STORE_COST / pre(BM))
    # Orders per store at which three stores earn exactly what four do, city by city. Below it, orders did not move.
    res["plan3"]["crossover"] = {c: (1 - NIGHTS * STORE_COST / pre([c])) * by[c]["orders"] / (3 * NIGHTS) for c in BM}
    # Closing a city pays only if this much of the nightly store cost really stops.
    res["plan3"]["saving_needed_gh"] = pre(GH) / (len(GH) * 4 * NIGHTS)
    # The plan closes ten stores. It breaks even when this much of each store's nightly cost stops.
    res["plan3"]["saving_needed_plan"] = STORE_COST - plan(BM, 3, .9) / (10 * NIGHTS)
    be_orders = res["plan3"]["breakeven_keep"] / 100 * sum(by[c]["orders"] for c in BM)
    res["plan3"].update(breakeven_orders=be_orders, breakeven_pct_of_actual=100 * be_orders / sum(n_act[c] for c in BM))
    bm_o = sum(by[c]["orders"] for c in BM)
    def breakeven(basis):
        kd, kr = BASES[basis]
        return STORE_COST / (sum(by[c]["orders"] * (by[c]["margin_before_store_per_order"] - kd * extra[c][0] - kr * extra[c][1]) for c in BM) / bm_o)
    res["bases"] = [dict(basis=b, actual=float(con.execute(f"SELECT sum(margin - {kd}*discount - {kr}*refund_gmv) FROM fct_orders WHERE daypart='night'").fetchall()[0][0]),
                         actual_bm=float(con.execute(f"SELECT sum(margin - {kd}*discount - {kr}*refund_gmv) FROM fct_orders WHERE daypart='night' AND city IN ('Bengaluru', 'Mumbai')").fetchall()[0][0]),
                         fee_gh=plan(GH, 4, 1, b), four=plan(BM, 4, 1, b), three=plan(BM, 3, 1, b), three90=plan(BM, 3, .9, b), three75=plan(BM, 3, .75, b), breakeven=breakeven(b))
                    for b, (kd, kr) in BASES.items()]
    # Are customers tied to a store? With 4 night stores, chance alone gives 25% same-store pairs.
    res["same_store_pct"] = con.execute("""WITH n AS (SELECT store_id, lag(store_id) OVER (PARTITION BY customer_id ORDER BY ts_ist) AS prev
        FROM fct_orders WHERE daypart='night') SELECT 100.0*avg((store_id=prev)::INT) FROM n WHERE prev IS NOT NULL""").fetchall()[0][0]
    res["load"] = q("""WITH s AS (SELECT store_id, order_date, count(*) AS k, sum(on_time::INT) AS ok FROM fct_orders WHERE daypart='night' GROUP BY ALL)
        SELECT CASE WHEN k<25 THEN 'Under 25' WHEN k<40 THEN '25 to 39' WHEN k<50 THEN '40 to 49' ELSE '50 or more' END AS load, count(*) AS nights,
        100.0*sum(ok)/sum(k) AS on_time FROM s GROUP BY 1 ORDER BY min(k)""").to_dict("records")
    # What would make closing Gurugram and Hyderabad wrong? Their night customers would have to cut day spending.
    dm = con.execute("""SELECT sum(margin), count(DISTINCT customer_id) FROM fct_orders WHERE since_launch AND daypart='day' AND city IN ('Gurugram','Hyderabad')
        AND customer_id IN (SELECT customer_id FROM fct_orders WHERE daypart='night')""").fetchall()[0]
    gh_loss = -sum(by[c]["margin_total"] for c in GH)
    res["gh_stress"] = dict(day_margin=float(dm[0]), customers=dm[1], loss_with_fee=gh_loss, cut_needed_pct=100 * gh_loss / float(dm[0]))

    # Same margin under stricter accounting. The cost sheet charges only 22% of a discount and ignores refunds.
    res["sensitivity"] = q("""
      SELECT daypart, experiment_group, city, count(*) AS n, avg(margin)::DOUBLE AS cost_sheet,
        avg(margin - 0.78*discount)::DOUBLE AS full_discount,
        avg(margin - 0.22*refund_gmv)::DOUBLE AS refund_margin_lost,
        avg(margin - 0.78*discount - refund_gmv)::DOUBLE AS strict,
        avg(0.78*discount)::DOUBLE AS discount_gap, avg(refund_gmv)::DOUBLE AS refund_per_order
      FROM fct_orders WHERE since_launch GROUP BY GROUPING SETS ((daypart),(daypart,city),(daypart,experiment_group),(daypart,city,experiment_group))
      ORDER BY 1 DESC,3,2""").to_dict("records")
    strict = {}
    for r in res["sensitivity"]:
        if r["daypart"] == "night" and r["city"] in by and r["experiment_group"] == "control":
            b = by[r["city"]]
            strict[r["city"]] = dict(full_discount=b["margin_total"] - r["discount_gap"] * b["orders"],
                                     strict=b["margin_total"] - (r["discount_gap"] + r["refund_per_order"]) * b["orders"])
    res["fee_for_all_strict"] = strict

    # Margin walk per order.
    res["walk"] = q("""SELECT daypart, experiment_group, avg(0.22*gmv)::DOUBLE goods, -avg(0.22*discount)::DOUBLE discount,
      avg(delivery_fee)::DOUBLE fee, -avg(rider_cost)::DOUBLE rider, -avg(packaging_cost)::DOUBLE packaging,
      -avg(store_cost)::DOUBLE store, avg(margin)::DOUBLE margin, avg(margin_before_store)::DOUBLE before_store
      FROM fct_orders WHERE since_launch GROUP BY GROUPING SETS ((daypart),(daypart,experiment_group)) ORDER BY 1 DESC,2""").to_dict("records")
    res["band_city"] = q("""SELECT hour_band, city, count(*) n, avg(margin)::DOUBLE margin, avg(margin_before_store)::DOUBLE before_store
      FROM fct_orders WHERE since_launch GROUP BY CUBE (hour_band, city) ORDER BY 1,2""").to_dict("records")
    res["by_hour"] = q("""SELECT hr, count(*) n, avg(margin)::DOUBLE margin FROM fct_orders WHERE since_launch GROUP BY 1 ORDER BY 1""").to_dict("records")

    # On-time: night looks better only because it promises 15 minutes, not 10.
    res["on_time"] = q("""SELECT daypart, avg(promised_minutes)::DOUBLE promise, avg(delivered_minutes)::DOUBLE avg_minutes,
      100*avg((delivered_minutes<=promised_minutes)::INT)::DOUBLE on_time, 100*avg((delivered_minutes<=10)::INT)::DOUBLE within_10,
      100*avg((delivered_minutes<=15)::INT)::DOUBLE within_15 FROM fct_orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC""").to_dict("records")

    # Habit. Do night customers shop more by day after launch? Compare change with non-night customers.
    u["night_user"] = u.night_orders > 0
    u["change"] = u.day_orders - u.pre_orders
    n, o = u[u.night_user], u[~u.night_user]
    res["day_halo"] = dict(night_pre=n.pre_orders.mean(), night_post=n.day_orders.mean(),
                           other_pre=o.pre_orders.mean(), other_post=o.day_orders.mean(),
                           did=diff(n.change, o.change), post=diff(n.day_orders, o.day_orders))
    # Of customers active at night in week 9, how many are active in each later week?
    wk = [f"w{w}" for w in range(9, 17)]
    res["retention"] = {g: [100 * (d.loc[d.w9 > 0, w] > 0).mean() for w in wk] for g, d in (("free", u[u.t]), ("control", u[~u.t]))}
    res["base_active"] = {g: [100 * (d.loc[d.night_orders > 0, w] > 0).mean() for w in wk] for g, d in (("free", u[u.t]), ("control", u[~u.t]))}
    res["max_orders_store_night"] = q("SELECT city, max(orders) mx, min(orders) mn, median(orders) md, quantile_cont(orders, .95) p95 FROM store_nights GROUP BY 1 ORDER BY 1").to_dict("records")
    res["_ot"] = {r[0]: float(r[1]) for r in con.execute("""SELECT experiment_group, 100.0*avg(on_time::INT) FROM fct_orders WHERE daypart='night' GROUP BY 1""").fetchall()}
    (ROOT / "outputs/economics.json").write_text(json.dumps(res, indent=1, default=float))
    return res


if __name__ == "__main__":
    import pandas as pd
    r = main()
    for k in ("fee_for_all", "scenarios", "sensitivity", "walk", "on_time", "max_orders_store_night", "bases", "load"):
        print("\n" + k); print(pd.DataFrame(r[k]).round(2).to_string())
    for k in ("plan3", "same_store_pct", "gh_stress", "fee_for_all_strict", "day_halo", "retention", "base_active", "actual_total"):
        print(k, json.dumps(r[k], default=float))
    print(pd.DataFrame(r["band_city"]).pivot(index="hour_band", columns="city", values="margin").round(1))
