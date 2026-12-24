# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

"""Free delivery vs control. Everything is measured per assigned user (intention to treat),
because assignment, not ordering, is what was randomised. Users are the unit of variance:
a user's orders are correlated, so order-level standard errors would be too small."""
import json
import duckdb
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from pipeline import DB, ROOT

Z = stats.norm.ppf(0.975)

USER_SQL = """
SELECT a.customer_id, (a.experiment_group = 'free_delivery') AS t, c.city,
  date_diff('day', c.signup_date, DATE '2026-09-28') AS tenure_days,
  count(o.order_id) FILTER (NOT since_launch)                              AS pre_orders,
  coalesce(sum(gmv) FILTER (NOT since_launch), 0)::DOUBLE                  AS pre_gmv,
  coalesce(sum(margin_before_store) FILTER (NOT since_launch), 0)::DOUBLE  AS pre_margin,
  count(o.order_id) FILTER (daypart='night')                               AS night_orders,
  coalesce(sum(gmv) FILTER (daypart='night'), 0)::DOUBLE                   AS night_gmv,
  coalesce(sum(margin_before_store) FILTER (daypart='night'), 0)::DOUBLE   AS night_margin,
  count(o.order_id) FILTER (since_launch AND daypart='day')                AS day_orders,
  coalesce(sum(margin_before_store) FILTER (since_launch AND daypart='day'), 0)::DOUBLE AS day_margin,
  """ + ",\n  ".join(f"count(o.order_id) FILTER (daypart='night' AND week={w}) AS w{w}" for w in range(9, 17)) + """
FROM assignment a JOIN customers c USING (customer_id) LEFT JOIN fct_orders o USING (customer_id)
GROUP BY ALL ORDER BY a.customer_id"""


def diff(a, b):
    """Welch difference in means, plus relative lift with a delta-method interval."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ma, mb, va, vb = a.mean(), b.mean(), a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    d, se = ma - mb, np.sqrt(va + vb)
    out = dict(free=ma, control=mb, diff=d, lo=d - Z * se, hi=d + Z * se, p=2 * stats.norm.sf(abs(d / se)))
    if mb:
        rse = np.sqrt(va / mb**2 + ma**2 * vb / mb**4)
        r = ma / mb - 1
        out.update(lift=100 * r, lift_lo=100 * (r - Z * rse), lift_hi=100 * (r + Z * rse))
    return out


def ratio_diff(n1, d1, n0, d0):
    """Difference in a ratio of sums (AOV, margin per order), clustered by user."""
    def r(n, d):
        n, d = np.asarray(n, float), np.asarray(d, float)
        v = n.sum() / d.sum()
        return v, ((n - v * d) ** 2).sum() / d.sum() ** 2
    (a, va), (b, vb) = r(n1, d1), r(n0, d0)
    se = np.sqrt(va + vb)
    rse = np.sqrt(va / b**2 + a**2 * vb / b**4)
    return dict(free=a, control=b, diff=a - b, lo=a - b - Z * se, hi=a - b + Z * se,
                p=2 * stats.norm.sf(abs((a - b) / se)), lift=100 * (a / b - 1),
                lift_lo=100 * (a / b - 1 - Z * rse), lift_hi=100 * (a / b - 1 + Z * rse))


def holm(ps):
    order, m, out, run = np.argsort(ps), len(ps), np.empty(len(ps)), 0
    for i, k in enumerate(order):
        run = max(run, min(1, (m - i) * ps[k]))
        out[k] = run
    return out


def main():
    con = duckdb.connect(str(DB), read_only=True)
    u = con.sql(USER_SQL).df()
    u["converted"] = (u.night_orders > 0).astype(int)
    u["repeated"] = (u.night_orders > 1).astype(int)
    u["any_pre"] = (u.pre_orders > 0).astype(int)
    u["all_margin"] = u.night_margin + u.day_margin
    T, C = u[u.t], u[~u.t]
    res = {"users": {"free": len(T), "control": len(C)}}

    # 1. Was the randomisation sound?
    res["srm_p"] = stats.chisquare([len(T), len(C)]).pvalue
    res["city_p"] = stats.chi2_contingency(pd.crosstab(u.city, u.t))[1]
    res["balance"] = [
        dict(metric=label, smd=(T[k].mean() - C[k].mean()) / u[k].std(), **diff(T[k], C[k]))
        for k, label in [("pre_orders", "Orders per user, 8 weeks before launch"),
                         ("pre_gmv", "GMV per user before launch"),
                         ("pre_margin", "Margin per user before launch"),
                         ("tenure_days", "Days since sign-up"),
                         ("any_pre", "Share who ordered at all before launch")]]
    # 2. Effects. Primary metric first; the rest carry Holm-adjusted p-values.
    ct, cc = T[T.converted == 1], C[C.converted == 1]
    eff = [
        dict(key="orders_per_user", metric="Night orders per assigned user", **diff(T.night_orders, C.night_orders)),
        dict(key="conversion", metric="Conversion: placed any night order", **diff(T.converted, C.converted)),
        dict(key="frequency", metric="Frequency: night orders per night customer", **diff(ct.night_orders, cc.night_orders)),
        dict(key="aov", metric="Night average order value (AOV)", **ratio_diff(T.night_gmv, T.night_orders, C.night_gmv, C.night_orders)),
        dict(key="margin_per_order", metric="Night margin per order, before store cost",
             **ratio_diff(T.night_margin, T.night_orders, C.night_margin, C.night_orders)),
        dict(key="night_margin_user", metric="Night margin per assigned user, before store cost", **diff(T.night_margin, C.night_margin)),
        dict(key="day_orders", metric="Day orders per assigned user", **diff(T.day_orders, C.day_orders)),
        dict(key="all_margin_user", metric="Total margin per assigned user, day and night", **diff(T.all_margin, C.all_margin)),
    ]
    for e, p in zip(eff[1:], holm([e["p"] for e in eff[1:]])):
        e["p_holm"] = p
    res["effects"] = eff

    # 3. Cross-check the primary interval with a user-level bootstrap.
    rng = np.random.default_rng(28)
    def boot(x, n=4000):
        v, k = np.unique(x, return_counts=True)
        return rng.multinomial(len(x), k / k.sum(), size=n) @ v / len(x)
    b = 100 * (boot(T.night_orders.values) / boot(C.night_orders.values) - 1)
    res["bootstrap_lift_ci"] = list(np.percentile(b, [2.5, 97.5]))

    # 4. CUPED: does pre-launch behaviour sharpen anything?
    def cuped(y, x):
        th = np.cov(u[y], u[x])[0, 1] / u[x].var()
        a = u[y] - th * (u[x] - u[x].mean())
        return dict(corr=np.corrcoef(u[y], u[x])[0, 1], **diff(a[u.t], a[~u.t]))
    res["cuped"] = {"night_orders": cuped("night_orders", "pre_orders"),
                    "day_orders": cuped("day_orders", "pre_orders"),
                    "day_margin": cuped("day_margin", "pre_margin"),
                    "all_margin": cuped("all_margin", "pre_margin")}

    # Sign-up tenure differs by about 3 days between groups. Adjust for it and see if the answer moves.
    X = pd.DataFrame({"const": 1.0, "t": u.t.astype(float), "tenure": u.tenure_days, "pre": u.pre_orders})
    X = pd.concat([X, pd.get_dummies(u.city, drop_first=True, dtype=float)], axis=1)
    fit = sm.OLS(u.night_orders.astype(float), X.astype(float)).fit(cov_type="HC1")
    lo, hi = fit.conf_int().loc["t"]
    base = C.night_orders.mean()
    res["adjusted"] = dict(diff=fit.params["t"], lo=lo, hi=hi, lift=100 * fit.params["t"] / base,
                           lift_lo=100 * lo / base, lift_hi=100 * hi / base, tenure_p=fit.pvalues["tenure"])

    # 5. Novelty. Lift each week, then one test: does the gap shrink with time?
    #    The slope is computed inside each user first, so repeated weeks are not treated as independent.
    weeks = list(range(9, 17))
    # Smallest lift each window could reliably show: 80% power, 5% two-sided, users as units
    def detectable(c):
        se = c.std() * np.sqrt(1 / len(T) + 1 / len(C))
        return 100 * (stats.norm.ppf(.975) + stats.norm.ppf(.8)) * se / c.mean()
    res["detectable_lift"] = dict(one_week=detectable(C["w16"]), two_weeks=detectable(C["w15"] + C["w16"]), eight_weeks=detectable(sum(C[f"w{w}"] for w in weeks)))
    res["weekly"] = [dict(week=w, **diff(T[f"w{w}"], C[f"w{w}"])) for w in weeks]
    x = np.array(weeks) - np.mean(weeks)
    slope = u[[f"w{w}" for w in weeks]].values @ x / (x**2).sum()
    res["novelty_slope"] = {k: v for k, v in diff(slope[u.t], slope[~u.t]).items() if "lift" not in k}
    early, late = [u[[f"w{w}" for w in ws]].sum(axis=1) for ws in (weeks[:4], weeks[4:])]
    res["early"] = diff(early[u.t], early[~u.t])
    res["late"] = diff(late[u.t], late[~u.t])

    last2 = u[["w15", "w16"]].sum(axis=1)
    res["last_two_weeks"] = diff(last2[u.t], last2[~u.t])
    # Growth's best counter-argument: the free group also earned a little more by day. Is it the waiver?
    # Users who never ordered at night never used the waiver, so a gain there points to chance.
    th = np.cov(u.day_margin, u.pre_margin)[0, 1] / u.pre_margin.var()
    adj = u.day_margin - th * (u.pre_margin - u.pre_margin.mean())
    nv = u.night_orders == 0
    res["day_margin_never_night"] = diff(adj[u.t & nv], adj[~u.t & nv])

    # 6. How big would the lift need to be to pay for the waived fee?
    m = next(e for e in eff if e["key"] == "margin_per_order")
    res["breakeven_lift"] = 100 * (m["control"] / m["free"] - 1)

    # 7. Did it work better in some cities? Exploratory: one test of any difference (Cochran's Q on log ratios).
    res["by_city"], logs, w = [], [], []
    for city in ("Bengaluru", "Mumbai", "Gurugram", "Hyderabad"):
        a, b = T[T.city == city], C[C.city == city]
        ma, mb = a.night_orders.mean(), b.night_orders.mean()
        logs.append(np.log(ma / mb))
        w.append(1 / (a.night_orders.var() / len(a) / ma**2 + b.night_orders.var() / len(b) / mb**2))
        mo = ratio_diff(a.night_margin, a.night_orders, b.night_margin, b.night_orders)
        res["by_city"].append(dict(city=city, users_free=len(a), users_control=len(b), breakeven_lift=100 * (mo["control"] / mo["free"] - 1),
                                   **diff(a.night_orders, b.night_orders)))
    logs, w = np.array(logs), np.array(w)
    res["city_differs_p"] = stats.chi2.sf((w * (logs - (w * logs).sum() / w.sum())**2).sum(), len(w) - 1)

    (ROOT / "outputs/experiment.json").write_text(json.dumps(res, indent=1, default=float))
    return res


if __name__ == "__main__":
    r = main()
    print("SRM p", r["srm_p"], "city p", r["city_p"], "breakeven lift", r["breakeven_lift"], "boot", r["bootstrap_lift_ci"])
    for k in ("balance", "effects", "weekly"):
        print(pd.DataFrame(r[k]).round(4).to_string())
    for k in ("novelty_slope", "early", "late", "adjusted"):
        print(k, json.dumps(r[k], default=lambda v: round(float(v), 4)))
