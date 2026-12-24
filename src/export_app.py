# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

"""Write the small files the dashboard reads, and the answer table. Run after pipeline.py."""
import json
import duckdb
from pipeline import DB, ROOT

QUESTIONS = {
    1: "How many delivered orders are there after cleaning (all 16 weeks)?",
    2: "What is the net GMV by city since launch, ranked?",
    3: "What share of orders since launch are night orders?",
    4: "What is the average order value of night and day orders since launch?",
    5: "What is the on-time % for night and day orders since launch?",
    6: "What is the contribution margin per order for night and day since launch?",
    7: "Which city has the most negative contribution margin per night order?",
    8: "What is the night repeat rate?",
    9: "What is the refund rate for night and day orders since launch?",
    10: "How many duplicate order rows were removed?",
    11: "How many raw rows have timestamps in UTC?",
    12: "How many night orders per assigned user did each experiment group place, and what is the lift?",
}


def say(n, d):
    r = d.to_dict("records")
    by = {x.get("daypart"): x for x in r}
    rs = lambda v: ("−" if v < 0 else "") + f"₹{abs(v):.2f}"
    return {
        1: lambda: f"{r[0]['delivered_orders']:,} orders",
        2: lambda: "; ".join(f"{x['rank']}. {x['city']} ₹{x['net_gmv']:,.2f}" for x in r),
        3: lambda: f"{r[0]['night_share_pct']:.2f}% ({r[0]['night_orders']:,} of {r[0]['all_orders']:,})",
        4: lambda: f"Night {rs(by['night']['aov'])}, day {rs(by['day']['aov'])}",
        5: lambda: f"Night {by['night']['on_time_pct']:.2f}%, day {by['day']['on_time_pct']:.2f}%",
        6: lambda: f"Night {rs(by['night']['margin_per_order'])}, day {rs(by['day']['margin_per_order'])}",
        7: lambda: f"{r[0]['city']}, {rs(r[0]['margin_per_order'])} per night order",
        8: lambda: f"{r[0]['night_repeat_rate_pct']:.2f}% ({r[0]['repeat_customers']:,} of {r[0]['night_customers']:,})",
        9: lambda: f"Night {by['night']['refund_rate_pct']:.2f}%, day {by['day']['refund_rate_pct']:.2f}%",
        10: lambda: f"{r[0]['duplicate_rows_removed']:,} rows",
        11: lambda: f"{r[0]['utc_rows']:,} rows",
        12: lambda: f"Free delivery {r[0]['night_orders_per_user']:.4f}, control {r[1]['night_orders_per_user']:.4f}, lift +{r[0]['lift_vs_control_pct']:.2f}%",
    }[n]()


def main():
    con = duckdb.connect(str(DB), read_only=True)
    app = ROOT / "data/app"
    app.mkdir(parents=True, exist_ok=True)
    con.execute(f"""COPY (
      SELECT CAST(substr(order_id, 2) AS INT) AS order_no, CAST(substr(customer_id, 2) AS INT) AS customer_no,
        store_id, city, ts_ist, order_date, hr::UTINYINT AS hr, week::UTINYINT AS week, since_launch, daypart, hour_band,
        experiment_group, promo_code, gmv::FLOAT AS gmv, discount::FLOAT AS discount, delivery_fee::FLOAT AS delivery_fee,
        refund_gmv::FLOAT AS refund_gmv, on_time, delivered_minutes::UTINYINT AS delivered_minutes,
        margin_before_store::FLOAT AS margin_before_store, store_cost::FLOAT AS store_cost, margin::FLOAT AS margin
      FROM fct_orders ORDER BY week, store_id, ts_ist) TO '{app}/orders.parquet' (FORMAT parquet, COMPRESSION zstd)""")
    con.execute(f"COPY (SELECT a.experiment_group, c.city, count(*) AS users FROM assignment a JOIN customers c USING (customer_id) GROUP BY ALL ORDER BY ALL) TO '{app}/assigned_users.csv' (HEADER)")
    for t in ("dq_log", "dq_waterfall", "dq_impact"):
        con.execute(f"COPY (SELECT * FROM {t} ORDER BY 1) TO '{ROOT}/outputs/{t}.csv' (HEADER)")

    answers = []
    for n, text in QUESTIONS.items():
        sql = (ROOT / f"sql/questions/q{n:02d}.sql").read_text().strip()
        d = con.sql(sql).df()
        answers.append(dict(n=n, question=text, answer=say(n, d), sql=sql, rows=json.loads(d.to_json(orient="records"))))
    (ROOT / "outputs/answers.json").write_text(json.dumps(answers, indent=1, ensure_ascii=False))
    md = ["# Answer table", "", "Built by `src/export_app.py` from `sql/questions/`. Do not edit by hand.", "",
          "| # | Question | Answer | Query |", "|---|---|---|---|"]
    md += [f"| {a['n']} | {a['question']} | {a['answer']} | [q{a['n']:02d}.sql](../sql/questions/q{a['n']:02d}.sql) |" for a in answers]
    for a in answers:
        md += ["", f"## Q{a['n']}. {a['question']}", "", f"**{a['answer']}**", "", "```sql", a["sql"], "```", "",
               "| " + " | ".join(a["rows"][0]) + " |", "|" + "---|" * len(a["rows"][0])]
        md += ["| " + " | ".join(str(v) for v in r.values()) + " |" for r in a["rows"]]
    (ROOT / "outputs/answers.md").write_text("\n".join(md) + "\n")
    return answers


if __name__ == "__main__":
    for a in main():
        print(a["n"], a["answer"])
