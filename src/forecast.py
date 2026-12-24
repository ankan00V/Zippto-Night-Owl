# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

"""4-week night demand forecast (23 Nov to 20 Dec 2026), back-tested on held-out weeks."""
import json
import duckdb
import numpy as np
import pandas as pd
import statsmodels.api as sm
from pipeline import DB, ROOT


def load():
    con = duckdb.connect(str(DB), read_only=True)
    d = con.sql("""SELECT order_date AS day, city, experiment_group AS grp, count(*) AS n
                   FROM fct_orders WHERE daypart='night' GROUP BY ALL""").df()
    d["day"] = pd.to_datetime(d.day)
    users = con.sql("SELECT city, experiment_group AS grp, count(*) users FROM assignment JOIN customers USING (customer_id) GROUP BY ALL").df()
    return d, users


def design(days, trend):
    X = pd.DataFrame({"const": 1.0}, index=days)
    for k in range(1, 7):
        X[f"dow{k}"] = (days.day_of_week == k).astype(float)
    if trend:
        X["t"] = (days - pd.Timestamp("2026-09-28")).days / 7.0
    return X


def fit_predict(y, future, trend):
    """Poisson rate by weekday, optional log-linear weekly trend; dispersion from Pearson residuals."""
    m = sm.GLM(y.values, design(y.index, trend), family=sm.families.Poisson()).fit(scale="X2")
    return m, m.get_prediction(design(future, trend)).predicted_mean


def main():
    d, users = load()
    days = pd.date_range("2026-09-28", "2026-11-22")
    S = d.groupby(["day", "grp"]).n.sum().unstack().reindex(days).fillna(0)
    total = S.sum(axis=1)

    # Back-test: train on the first 4, 5 and 6 weeks, predict everything after, score daily MAPE.
    def m_flat(tr, te): return fit_predict(tr.sum(axis=1).iloc[-14:], te, False)[1]  # same 14-night window as the average
    def m_trend(tr, te): return fit_predict(tr.sum(axis=1), te, True)[1]
    def m_split(tr, te):  # control flat; free group trends down but never below control's per-user rate
        c = fit_predict(tr["control"], te, False)[1]
        f = fit_predict(tr["free_delivery"], te, True)[1]
        return c + np.maximum(f, c * 21098 / 20902)
    def m_naive(tr, te): return np.array([tr.sum(axis=1).iloc[-7:].iloc[(x - tr.index[0]).days % 7] for x in te])
    def m_mean(tr, te): return np.full(len(te), tr.sum(axis=1).iloc[-14:].mean())
    models = {"Same night last week": m_naive, "Average of last 14 nights": m_mean,
              "Weekday pattern, last 14 nights": m_flat, "Weekday pattern, one trend": m_trend,
              "Groups modelled separately": m_split}
    bt = []
    for name, f in models.items():
        errs, bias = [], []
        for w in (4, 5, 6):
            tr, te = S.iloc[: 7 * w], S.index[7 * w:]
            p, a = f(tr, te), total[te].values
            errs.append(100 * np.mean(np.abs(p - a) / a)); bias.append(100 * (p.sum() / a.sum() - 1))
        bt.append(dict(model=name, mape=np.mean(errs), bias=np.mean(bias), mape_by_origin=errs))

    # The plain 14-night average wins, and its error is already at the Poisson noise floor, so it is the model.
    # Bands (80%) carry the uncertainty in the level and the night-to-night noise.
    noise_floor = 100 * np.sqrt(2 / np.pi) / np.sqrt(total.mean())
    fut = pd.date_range("2026-11-23", periods=28)
    rng = np.random.default_rng(28)
    def level(y, scale=1.0, n=4000):
        phi = max(1.0, y.var(ddof=1) / y.mean())
        mu = rng.normal(y.mean(), np.sqrt(phi * y.mean() / len(y)), (n, 1)) * scale
        return np.maximum(0, rng.normal(np.repeat(mu, 28, axis=1), np.sqrt(phi * mu)))
    as_run = level(total.iloc[-14:])
    fee_all = level(S["control"].iloc[-28:], 42000 / 20902)  # control has no trend, so use 4 weeks
    # The recommended plan: Bengaluru and Mumbai, everyone pays, three stores each, 90% of demand kept.
    bm = d[(d.grp == "control") & d.city.isin(["Bengaluru", "Mumbai"])]
    ub = users[users.city.isin(["Bengaluru", "Mumbai"])]
    y_bm = bm.groupby("day").n.sum().reindex(days).fillna(0).iloc[-28:]
    plan = level(y_bm, 0.9 * ub.users.sum() / ub[ub.grp == "control"].users.sum())
    hits = []
    for w in (4, 5, 6):
        y, te = total.iloc[7 * w - 14: 7 * w], total.iloc[7 * w:]
        sd = np.sqrt(max(1.0, y.var(ddof=1) / y.mean()) * y.mean() * (1 + 1 / 14))
        hits += list(abs(te - y.mean()) <= 1.2816 * sd)
    def summarise(x):
        w = x.reshape(len(x), 4, 7).sum(axis=2)
        return dict(daily=[dict(day=str(k.date()), mean=x[:, i].mean(), lo=np.percentile(x[:, i], 10), hi=np.percentile(x[:, i], 90)) for i, k in enumerate(fut)],
                    weekly=[dict(week=17 + i, mean=w[:, i].mean(), lo=np.percentile(w[:, i], 10), hi=np.percentile(w[:, i], 90)) for i in range(4)],
                    total=dict(mean=x.sum(1).mean(), lo=np.percentile(x.sum(1), 10), hi=np.percentile(x.sum(1), 90)))
    # City view for the fee-for-all case: each city's control rate over the last 4 weeks, scaled to all its users.
    c4 = d[(d.grp == "control") & (d.day >= "2026-10-26")].groupby("city").n.sum()
    uc = users.pivot(index="city", columns="grp", values="users")
    per = (c4 / uc["control"] * uc.sum(axis=1) / 28 / 4).to_dict()
    dow = total.groupby(total.index.day_of_week).mean()
    out = dict(history=[dict(day=str(k.date()), n=float(v), free=float(S.free_delivery[k]), control=float(S.control[k])) for k, v in total.items()],
               as_run=summarise(as_run), fee_all=summarise(fee_all), plan=summarise(plan), backtest=bt, noise_floor=noise_floor, band_coverage=100 * np.mean(hits),
               city_orders_per_store_night=per, weekday=[float(v) for v in dow])
    (ROOT / "outputs/forecast.json").write_text(json.dumps(out, indent=1, default=float))
    return out


if __name__ == "__main__":
    r = main()
    print(pd.DataFrame(r["backtest"]).round(2).to_string())
    for k in ("as_run", "fee_all", "plan"): print(k, r[k]["weekly"], r[k]["total"])
    print(r["noise_floor"], r["band_coverage"], r["city_orders_per_store_night"], np.round(r["weekday"], 0))
