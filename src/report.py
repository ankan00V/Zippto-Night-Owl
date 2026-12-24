# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

"""Build docs/zippto_night_owl_report.pdf and docs/cfo_memo.pdf. Results are read from outputs/ and the cleaned database.

Layout rule, set by the owner on 23 December: keep it uncluttered. The memo is 1 page and the report is 11 pages. Do not squeeze it into fewer.
"""
import base64
import csv
import html as H
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path
import duckdb
import ask
import charts as C
from pipeline import DB, ROOT

J = lambda n: json.loads((ROOT / f"outputs/{n}.json").read_text())
X, F, A, Q = J("experiment"), J("economics"), J("answers"), J("forecast")
E = {e["key"]: e for e in X["effects"]}
CSVS = {n: list(csv.DictReader(open(ROOT / f"outputs/{n}.csv"))) for n in ("dq_log", "dq_waterfall", "dq_impact")}


def inr(v, d=0):
    s, a = "−" if v < 0 else "", abs(v)
    return f"{s}₹{a/1e7:.2f} crore" if a >= 1e7 else f"{s}₹{a/1e5:.2f} lakh" if a >= 1e5 else f"{s}₹{a:,.{d}f}"
def lakh(v): return ("−" if v < 0 else "") + f"₹{abs(v)/1e5:.2f} lakh"
def pct(v, d=1, sign=False):
    v = 0.0 if abs(v) < .5 * 10**-d else v
    return ("−" if v < 0 else "+" if sign and v > 0 else "") + f"{abs(v):.{d}f}%"
def pv(p): return "&lt;0.001" if p < .001 else f"{p:.3f}"
def neg(s): return str(s).replace("-", "−")
def table(head, rows, num=(), cls=""):
    c = lambda i: ' class="n"' if i in num else ""
    return (f'<table class="{cls}"><thead><tr>' + "".join(f"<th{c(i)}>{h}</th>" for i, h in enumerate(head)) + "</tr></thead><tbody>" +
            "".join("<tr>" + "".join(f"<td{c(i)}>{v}</td>" for i, v in enumerate(r)) + "</tr>" for r in rows) + "</tbody></table>")


walk = {(r["daypart"], r["experiment_group"] if isinstance(r["experiment_group"], str) else None): r for r in F["walk"]}
N, D = walk["night", None], walk["day", None]
fee = {r["city"]: r for r in F["fee_for_all"]}
P3, B = F["plan3"], F["bases"]
keep = {r["keep"]: r for r in P3["by_keep"]}
halo, gh = F["day_halo"]["did"], F["gh_stress"]
ans = {a["n"]: a for a in A}
ot = {r["daypart"]: r for r in F["on_time"]}

BM, GH = "Bengaluru", "Gurugram"
OPT = {(o["cities"][0], o["stores"]): o for o in F["options"]}
o3, o4 = OPT[BM, 3], OPT[BM, 4]
busiest = {r["city"]: r["mx"] for r in F["max_orders_store_night"]}
imp = {r["if_left_unfixed"]: r for r in CSVS["dq_impact"]}
refund_wrong = float(imp["Refund counted at its own timestamp"]["wrong"])
refund_right = ans[9]["rows"][0]["refund_rate_pct"]
con = duckdb.connect(str(DB), read_only=True)
one = lambda s: con.execute(s).fetchall()[0][0]
test_dups = one("SELECT count(*) - count(DISTINCT order_id) FROM typed_orders WHERE is_test")
spaced = one("SELECT count(*) FROM typed_orders WHERE raw_city <> trim(raw_city)")
LINKS = json.loads(p.read_text()) if (p := ROOT / "docs/links.json").exists() else {}
links = " ".join(f'{n}: <a href="{u}">{u.removeprefix("https://")}</a>.' for n, u in LINKS.items())

def ask_sql(q): return ask.to_sql(ask.parse_rules(q)[0]).replace("\n", " ").replace("  ", " ").replace("  ", " ")

CSS = """
@page {size: A4; margin: 15mm 18mm 13mm; @bottom-right {content: counter(page); font: 9pt 'Inter Tight'; color: #5F6472}}
* {box-sizing: border-box} html {-webkit-print-color-adjust: exact; print-color-adjust: exact}
body {font: 400 10pt/1.5 'Inter Tight', sans-serif; letter-spacing: -.006em; color: #0B0B0F; margin: 0}
h1, h2 {font-family: Newsreader, serif; font-weight: 330; letter-spacing: -.035em; line-height: 1.02; text-wrap: balance}
h1 {font-size: 27pt; margin: 0} h2 {font-size: 25pt; margin: 0 0 10pt}
h3 {font-size: 11pt; font-weight: 600; margin: 17pt 0 4pt; break-after: avoid}
p {margin: 0 0 7pt; max-width: 74ch; text-wrap: pretty} li {text-wrap: pretty} .m, .cap {color: #5F6472} section {break-before: page}
.banner {color: #fff; background: #0A1450 SKYB center/cover; padding: 14pt 16pt 15pt; margin: 0 0 10pt} .banner p {margin: 0 0 6pt; font-size: 9pt; color: #DCE4FF} .banner h1 {max-width: 62%} .last {display: flex; justify-content: space-between; gap: 10pt}
.chart {color: #fff; background: #0A1450 SKYC center/100% 100%; padding: 14pt 0 0; margin: 0 0 3pt; position: relative} .chart h2 {margin: 0 16pt 4pt; max-width: 52%; font-size: 24pt} .chart p {margin: 0 16pt; max-width: 46%; color: #DCE4FF} .chart svg {display: block; margin-bottom: -1.5pt; position: relative; background: linear-gradient(transparent 92%, #fff 92%)}
.two {display: grid; grid-template-columns: 1fr 1fr; gap: 18pt} .two > * {min-width: 0}
table {border-collapse: collapse; width: 100%; margin: 5pt 0 10pt; font-size: 9.2pt; line-height: 1.38}
th {text-align: left; font-weight: 500; color: #5F6472; border-bottom: .8pt solid #0B0B0F; padding: 2.5pt 8pt 2.5pt 0; vertical-align: bottom}
td {border-bottom: .6pt solid #E3E5EA; padding: 4.4pt 8pt 4.4pt 0; vertical-align: top} tr {break-inside: avoid}
a {color: #1B48E8; text-decoration: none} .n {text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; padding-left: 8pt} .n + td:not(.n), .n + th:not(.n) {padding-left: 12pt}
ol, ul {margin: 0 0 6pt; padding-left: 15pt} li {margin-bottom: 2.5pt}
b {font-weight: 600} code {font: 8pt/1.35 Menlo, monospace} pre {font: 7.4pt/1.38 Menlo, monospace; background: #F4F5F8; padding: 6pt 8pt; white-space: pre-wrap; margin: 2pt 0 8pt; break-inside: avoid}
.memo {font-size: 9.6pt; line-height: 1.42} .memo h3 {margin-top: 9pt} .memo .banner {padding: 11pt 15pt 12pt} .memo h1 {font-size: 24pt} .memo p {margin-bottom: 5pt; max-width: none} .memo li {margin-bottom: 3pt} .memo .banner {margin-bottom: 0} .memo table {margin-bottom: 5pt} .memo td {padding-top: 3pt; padding-bottom: 3pt} .cap {font-size: 8.8pt; margin: 2pt 0 3pt !important}
.appendix h2 {font-size: 20pt; margin-bottom: 4pt} .appendix .q h3 {margin: 4pt 0 1pt; font-size: 8.6pt} .appendix .q pre {font-size: 6.5pt; line-height: 1.24; padding: 3pt 7pt; margin-bottom: 2pt}
.dq td {padding-top: 3.2pt; padding-bottom: 3.2pt} .dq h3 {margin-top: 12pt} .dq table {margin-bottom: 6pt}
.q {break-inside: avoid} .q h3 {margin: 5pt 0 1pt; font-size: 8.8pt; line-height: 1.3} .q h3 span {font-weight: 400} .q pre {margin-bottom: 3pt; font-size: 6.9pt; line-height: 1.3; padding: 4pt 8pt}
"""
IMG = lambda n: "url(data:image/jpeg;base64," + base64.b64encode((ROOT / f"docs/assets/{n}.jpg").read_bytes()).decode() + ")"
CSS = CSS.replace("SKYB", IMG("sky_banner")).replace("SKYC", IMG("sky_chart"))

b0, b2, b3 = B[0], B[2], B[3]
memo = f"""<div class="memo">
<div class="banner"><p>Zippto Night Owl. Memo to the CFO, 22 December 2026. Covers 28 September to 22 November.</p>
<h1>Nights lose money. Close them in two cities, and run fewer stores in the other two.</h1></div>
<h3>Decision</h3>
<ol><li>End free night delivery now. Every customer pays the ₹25 fee.</li>
<li>Stop nights in Gurugram and Hyderabad. Even with the fee they would lose {lakh(gh['loss_with_fee'])} every 8 weeks.</li>
<li>Try three night stores each in Bengaluru and Mumbai instead of four, for 4 weeks.</li></ol>
<p>Start the first today. Before the second, please confirm that the store cost really stops. Before the third, also confirm how discounts and refunds are paid for.</p>
<p>Nights lost {lakh(-F['actual_total'])} in 8 weeks. This plan would earn {lakh(keep[.9]['margin'])} if 90% of orders stay, which is our assumption, and {lakh(o3['none_move'])} if no customer switches store.</p>
<h3>Evidence</h3>
<p><b>Night stores are too quiet to cover their cost.</b> Each night order loses ₹{abs(N['margin']):.2f}, while each day order makes ₹{D['margin']:.2f}. A store costs ₹2,300 a night. With everyone paying ₹25 it needs about 37 orders to cover that, and only Bengaluru gets there.</p>
<p><b>Free delivery does not pay for itself.</b> In a random test on 42,000 users it raised night orders by {pct(E['orders_per_user']['lift'])}. It needed {X['breakeven_lift']:.0f}%. The effect started at {pct(X['weekly'][0]['lift'], 0, True)} and was too small to measure by the eighth week.</p>
<div class="two"><div><p class="cap">Night orders per store if all pay ₹25, four stores each</p>{C.breakeven(F['fee_for_all'])}</div>
<div><p class="cap">Extra night orders from free delivery, by week, 95% interval</p>{C.lift(X['weekly'], E['orders_per_user']['lift'])}</div></div>
<p><b>The habit is real, but it stays at night.</b> Growth is right that {ans[8]['rows'][0]['night_repeat_rate_pct']:.0f}% of night customers came back at night. They did not order more by day.</p>
<h3>Risks</h3>
<ul><li>If Zippto pays promo discounts in full, the plan earns only {lakh(b2['three90'])}. If refunded orders are also a total loss, it loses {lakh(-b3['three90'])} and we should not run it.</li>
<li>We assume the full ₹2,300 stops when a store closes. With 90% of orders kept, the plan breaks even only if at least ₹{P3['saving_needed_plan']:,.0f} of it stops.</li>
<li>We have never closed a night store. The plan loses money if fewer than {P3['breakeven_keep']:.0f}% of orders stay in Bengaluru and Mumbai.</li>
<li>The data ends on 22 November and shows no change at Dussehra or Diwali. The data team should confirm it is complete.</li></ul>
<h3>When to stop: orders per store per night, after 4 weeks</h3>
{table(["City", "Keep three stores", "Go back to four", "Close"], [["Bengaluru", f"{math.ceil(P3['crossover'][BM]):.0f} or more", f"{b0['breakeven']:.0f} to {math.ceil(P3['crossover'][BM]) - 1:.0f}", f"Below {b0['breakeven']:.0f}"], ["Mumbai", f"{b0['breakeven']:.0f} or more", "Not worth it, four stores only break even", f"Below {b0['breakeven']:.0f}"]])}
<p class="last"><span>If Zippto pays discounts in full, close below {b2['breakeven']:.0f} in both cities and otherwise keep three.</span>{f'<a href="{LINKS["Live dashboard"]}">{LINKS["Live dashboard"].removeprefix("https://")}</a>' if LINKS else ''}</p>
</div>"""

dq = CSVS["dq_log"]
fm = lambda m, v: inr(float(v)) if "rupees" in m else f"{float(v):.2f}%" if "%" in m else f"{float(v):,.0f}"
quality = f"""<section class="dq"><h2>Data quality: {int(CSVS['dq_waterfall'][0]['rows_after']):,} raw rows became {int(CSVS['dq_waterfall'][-1]['rows_after']):,} delivered orders</h2>
<p>GMV means the value of the goods ordered, before discounts. Every fix is a step in <code>sql/01_clean.sql</code>. One of the two order systems saved its times in UTC. Some orders were saved by both, and after the fix their times match to the second.</p>
<h3>Rows before and after</h3>
{table(["Step", "Change", "Rows left"], [[r['stage'], "" if r['change'] == '0' else f"−{abs(int(r['change'])):,}", f"{int(r['rows_after']):,}"] for r in CSVS['dq_waterfall']], (1, 2))}
<h3>Every issue, rows affected and the fix</h3>
<p>These are raw counts, before duplicates are removed, so some are higher than above.</p>
{table(["Issue", "Raw rows", "Fix"], [[r['issue'].replace('Duplicates that are not byte-identical (part of issue 1)', 'Of these, copies that do not match exactly'), f"{int(r['rows_affected']):,}", H.escape(r['fix'])] for r in dq], (1,))}
<h3>What each mistake would have done to an answer</h3>
{table(["If left unfixed", "Number affected", "Would read", "Correct"], [[r['if_left_unfixed'], r['metric'].replace(', rupees','').replace(', %',''), fm(r['metric'], r['wrong']), fm(r['metric'], r['correct'])] for r in CSVS['dq_impact'] if r['if_left_unfixed'] != 'Refund counted at its own timestamp'], (2, 3))}
<h3>The hardest call: which clock a refund uses</h3>
<p>Every refund is stamped exactly 6 hours after its order, so a refund for a 9 PM order looks like a 3 AM event. By that clock the night refund rate is {refund_wrong:.2f}%. Tied back to the original order, it is {refund_right:.2f}%.</p></section>"""

band = {}
for r in F["band_city"]:
    band[r["hour_band"] if isinstance(r["hour_band"], str) else "All hours", r["city"] if isinstance(r["city"], str) else "All"] = r["margin"]
cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
steps = lambda r, aov: [(f"22% of|₹{aov:.0f}", r["goods"]), ("22% of|discount", r["discount"]), ("Delivery|fee", r["fee"]), ("Rider", r["rider"]), ("Packaging", r["packaging"])] + ([("Night|store", r["store"])] if r["store"] < -1 else [])
unit = f"""<section><div class="chart"><h2>Are night orders margin-positive? Not in any city</h2><p>Contribution margin per order by hour, since launch.</p>{C.hours(F['by_hour'], N['margin'], D['margin'])}</div>
<h3>How the margin is built, per order</h3>
<div class="two"><div>{C.walk(steps(N, ans[4]['rows'][0]['aov']), "Night")}</div><div>{C.walk(steps(D, ans[4]['rows'][1]['aov']), "Day")}</div></div>
<p>The first bar is 22% of the average order (GMV). Take off 22% of the discount and add the delivery fee to get net revenue. Then take off the rider, ₹7 of packaging and, at night, the store: ₹2,300 for each of 16 stores on each of 56 nights. Every store had orders every night. Bars are rounded.</p>
<p>Before the store cost, a night order earns ₹{N['before_store']:.2f}. The problem is too few orders, not the order itself.</p>
<h3>Margin per order by hour band and city, in rupees</h3>
{table(["Hour band"] + cities + ["All cities"], [[k] + [neg(f"{band[k, c]:.2f}") for c in cities + ["All"]] for k in ["00-04 Night", "06-11 Morning", "11-16 Midday", "16-22 Evening", "22-24 Late", "All hours"]], (1, 2, 3, 4, 5))}
<p>Before the store cost, the four cities earn nearly the same per night order. Bengaluru and Mumbai simply get about twice as many orders per store. Nobody ordered between 4 AM and 6 AM.</p></section>"""

def full(a):
    r = a["rows"]
    if a["n"] == 2:
        return "<br>".join(f"{x['rank']}. {x['city']} ₹{x['net_gmv']:,.2f}" for x in r)
    return H.escape(a["answer"])
REPO = "https://github.com/ankan00V/Zippto-Night-Owl/blob/main"
twelve = f"""<section><h2>The 12 business questions</h2><p>Night is midnight to 4 AM IST. Since launch means from 28 September 2026. The queries are in the appendix and in <code>sql/questions</code>.</p>
{table(["", "Question", "Answer", "Query"], [[a['n'], H.escape(a['question']), f"<b>{full(a)}</b>", f'<a href="{REPO}/sql/questions/q{a["n"]:02d}.sql">q{a["n"]:02d}.sql</a>'] for a in A])}
<h3>Notes</h3>
<ul><li>Question 5: night looks more punctual because it promises 15 minutes and day promises 10. Held to 10 minutes, night would score {ot['night']['within_10']:.1f}%.</li>
<li>Question 7: Gurugram is close behind at {C.rupee(ans[7]['rows'][1]['margin_per_order'], 2)}.</li>
<li>Question 10: {test_dups} of the duplicates are test orders. Removing test orders first gives {ans[10]['rows'][0]['duplicate_rows_removed'] - test_dups:,}.</li>
<li>Question 12: this is an 8-week average of an effect that faded.</li></ul></section>"""
appendix = f"""<section class="appendix"><h2>Appendix: the 12 queries</h2><p>They run on the tables built by <code>sql/01_clean.sql</code> and <code>sql/02_margin.sql</code>.</p>
{"".join(f'<div class="q"><h3>{a["n"]}. {H.escape(a["question"])}</h3><pre>{H.escape(a["sql"])}</pre></div>' for a in A)}</section>"""

cum = {g: [100 * r[1] / X["users"][k] for r in con.execute("""SELECT w, sum(count(*)) OVER (ORDER BY w) FROM (SELECT customer_id, min(week) AS w FROM fct_orders
        WHERE daypart='night' AND experiment_group=? GROUP BY 1) GROUP BY w ORDER BY w""", [g]).fetchall()] for g, k in (("free_delivery", "free"), ("control", "control"))}
val = {"orders_per_user": lambda v: f"{v:.3f}", "conversion": lambda v: pct(100 * v), "frequency": lambda v: f"{v:.2f}", "day_orders": lambda v: f"{v:.3f}"}
g2 = lambda k: val.get(k, lambda v: f"₹{v:.2f}")
bal = X["balance"]
late, nn = X["last_two_weeks"], X["day_margin_never_night"]
yes = lambda b: "Yes" if b else "Slightly off"
exp = f"""<section><h2>Free delivery gave an early burst that faded</h2>
<p>From 28 September, {X['users']['free']:,} users picked at random got free night delivery and {X['users']['control']:,} paid ₹25. Free delivery raised night orders by {pct(E['orders_per_user']['lift'])}. It needed {X['breakeven_lift']:.0f}% to pay for itself, so we would stop it.</p>
<div class="two"><div><h3>The lift faded week by week</h3>{C.lift(X['weekly'], E['orders_per_user']['lift'])}</div><div><h3>Share of users who had tried nights</h3>{C.conversion(cum['free_delivery'], cum['control'])}</div></div>
<h3>What changed over 8 weeks</h3>
{table(["Measure", "Free", "Control", "Change", "95% interval", "p-value"], [[("<b>N" + e['metric'][1:] + "</b>") if i == 0 else e['metric'], g2(e['key'])(e['free']), g2(e['key'])(e['control']), pct(e['lift'], 1, True), f"{pct(e['lift_lo'], 1, True)} to {pct(e['lift_hi'], 1, True)}", pv(e.get('p_holm', e['p']))] for i, e in enumerate(X['effects'])], (1, 2, 3, 4, 5))}
<p class="m">The first row is the main measure. The other seven p-values are raised because we tested seven things at once (Holm's method). The intervals are not adjusted. Each user counts as one unit, whether or not they ordered. Frequency compares only people who ordered, so it describes rather than proves.</p>
<h3>Did it work better in some cities?</h3>
{table(["City", "Lift in night orders", "95% interval", "Lift needed to pay for itself"], [[c['city'], pct(c['lift'], 1, True), f"{pct(c['lift_lo'], 1, True)} to {pct(c['lift_hi'], 1, True)}", pct(c['breakeven_lift'], 0, True)] for c in X['by_city']], (1, 2, 3))}
<p>Not that we can tell. The cities differ no more than chance would allow (p = {pv(X['city_differs_p'])}). In every city, even the top of the range is far below the lift needed. We added this check after seeing the main result.</p></section>

<section><h2>How far to trust the experiment</h2>
<h3>Was the split fair?</h3>
{table(["Check", "Free", "Control", "p-value"], [["Users in each group", f"{X['users']['free']:,}", f"{X['users']['control']:,}", pv(X['srm_p'])], ["City mix", "", "", pv(X['city_p'])], ["Orders per user, 8 weeks before launch", f"{bal[0]['free']:.3f}", f"{bal[0]['control']:.3f}", pv(bal[0]['p'])], ["Days since sign-up", f"{bal[3]['free']:.0f}", f"{bal[3]['control']:.0f}", pv(bal[3]['p'])], ["Ordered at all before launch", pct(100*bal[4]['free']), pct(100*bal[4]['control']), pv(bal[4]['p'])]], (1, 2, 3))}
<p>Mostly. The last two rows differ slightly more than chance should allow. Adjusting for sign-up date, past orders and city leaves the lift at {pct(X['adjusted']['lift'])}, so they do not explain the result.</p>
<h3>Did it wear off?</h3>
<p>Yes, and the decline is not chance (p {'&lt; 0.001' if X['novelty_slope']['p'] < .001 else '= ' + pv(X['novelty_slope']['p'])}). The lift averaged {pct(X['early']['lift'], 1, True)} in the first four weeks and {pct(X['late']['lift'], 1, True)} in the last four. In the last two weeks it was {pct(late['lift'], 1, True)}, which could be zero (95% interval {pct(late['lift_lo'], 1, True)} to {pct(late['lift_hi'], 1, True)}). Week 16 alone was {pct(X['weekly'][-1]['lift'], 1)}, but its interval runs from {pct(X['weekly'][-1]['lift_lo'], 1, True)} to {pct(X['weekly'][-1]['lift_hi'], 1, True)}, so a small effect could remain. One week can reliably detect only a lift of about {X['detectable_lift']['one_week']:.0f}% or more.</p>
<h3>Could the result be wrong?</h3>
<p>The best argument against us is daytime spending. After adjusting for past behaviour, free delivery users brought in ₹{X['cuped']['day_margin']['diff']:.2f} more day margin each (p = {X['cuped']['day_margin']['p']:.3f}). But those who never ordered at night show the same gain (₹{nn['diff']:.2f}), so the offer probably did not cause it. Even if it did, free delivery loses ₹{-X['cuped']['all_margin']['diff']:.2f} per user.</p>
<p>The night loss is clear. The loss over the whole day is less certain: p = {E['all_margin_user']['p']:.3f} alone and {E['all_margin_user']['p_holm']:.3f} after correcting for the other measures.</p>
<p>Both groups share the same riders, so free orders could have slowed everyone. We saw little sign of it: on-time was {pct(F['load'][0]['on_time'])} on the quietest store-nights and {pct(F['load'][-1]['on_time'])} on the busiest.</p>
<p>The test compared ₹0 with ₹25 only. It cannot say what ₹35 would do, or how people react when a perk is taken away.</p></section>"""

bt = sorted(Q["backtest"], key=lambda r: r["mape"])
SHORT = dict(zip([b["basis"] for b in B], ["Cost sheet", "No 22% on refunded goods", "Discounts paid in full", "Discounts in full, refunds a total loss"]))
plan = f"""<section><h2>Charge everyone, close two cities, test three stores in the others</h2>
<p>Each step adds to the one before. Figures cover 8 weeks. They take the group that paid ₹25 and scale it up to all users.</p>
{C.ladder([("Nights as run", F['actual_total']), ("All pay ₹25, four cities", sum(fee[c]['margin_total'] for c in cities)), ("Close Gurugram and Hyderabad", b0['four']), ("Three stores each, 90% kept", keep[.9]['margin'])])}
<h3>If everyone pays ₹25 and all four stores stay open</h3>
{table(["City", "Orders per store per night", "Needed to break even", "Result", "95% interval"], [[c, f"{fee[c]['orders_per_store_night']:.1f}", f"{fee[c]['breakeven_orders']:.1f}", lakh(fee[c]['margin_total']), f"{lakh(fee[c]['lo'])} to {lakh(fee[c]['hi'])}"] for c in cities], (1, 2, 3, 4))}
<p>Bengaluru makes money, Mumbai is a coin flip, and the other two are far short. They would need a fee of about ₹70, even if no customer left over it.</p>
<h3>Why three stores in Bengaluru and Mumbai</h3>
<p>Three stores beat four if we keep at least {P3['beats_four_above']:.0f}% of orders. We keep 75% even if nobody switches store. People probably will switch: a customer's next night order comes from the same store only {F['same_store_pct']:.0f}% of the time, which is what chance gives with four stores.</p>
<p>Two stores could earn more. But each Bengaluru store would then average {OPT[BM, 2]['load90']['Bengaluru']:.0f} orders a night, and the busiest night any store has had is {max(busiest.values())}. Test three first.</p>
<h3>Why none in Gurugram and Hyderabad</h3>
<p>Three stores each lose money even if every order moves. Two would earn {lakh(OPT[GH, 2]['keep90'])} if 90% stay but lose {lakh(-OPT[GH, 2]['none_move'])} if none move. Look again once the trial shows whether orders move.</p></section>

<section><h2>What could change the plan</h2>
<h3>How many orders move when a store closes</h3>
<p>The result over 8 weeks, by how many night stores stay open in each city. One store per city is left out. At 90% each would need {min(min(o['load90'].values()) for o in F['options'] if o['stores'] == 1):.0f} to {max(max(o['load90'].values()) for o in F['options'] if o['stores'] == 1):.0f} orders a night, and the busiest night any store has had is {max(busiest.values())}. Two stores in Bengaluru would also pass that, so test three first.</p>
{table(["Night stores in each city", "None move", "90% stay", "All move", "Orders per store at 90%"], [[f"{' and '.join(o['cities'])}, {o['stores']}", lakh(o['none_move']), lakh(o['keep90'] if o['keep90'] is not None else o['none_move']), lakh(o['all_move'] if o['stores'] < 4 else o['none_move']), " and ".join(f"{v:.0f}" for v in o['load90'].values()) if o['load90'] else " and ".join(f"{fee[c]['orders_per_store_night']:.0f}" for c in o['cities'])] for o in F['options'] if o['stores'] > 1], (1, 2, 3, 4))}
<h3>How discounts and refunds are counted</h3>
<p>The cost sheet charges us 22% of each promo discount and has no line for refunds. This shows Bengaluru and Mumbai if that is too generous.</p>
{table(["Accounting", "As run", "Four stores", "Three, none move", "Three, 90% stay", "Break-even orders"], [[SHORT[b['basis']], lakh(b['actual_bm']), lakh(b['four']), lakh(b['three75']), lakh(b['three90']), f"{b['breakeven']:.0f}"] for b in B], (1, 2, 3, 4, 5))}
<h3>How much of the store cost really stops</h3>
<p>Some of the ₹2,300 may be staff and rent we pay anyway. Closing Gurugram and Hyderabad pays only if at least ₹{P3['saving_needed_gh']:,.0f} of it stops. The whole plan needs ₹{P3['saving_needed_plan']:,.0f} to break even at 90%.</p>
<h3>What the two closed cities spend by day</h3>
<p>Their night customers also bring {lakh(gh['day_margin'])} of day margin over 8 weeks. They would have to cut that by {gh['cut_needed_pct']:.0f}% to cancel the saving. Track it for 4 weeks after closing, and look again if it falls more than 10%.</p></section>"""

bonus = f"""<section><h2>Bonus: day orders, a four-week forecast, and a chat over the data</h2>
<h3>Do night users order more during the day too?</h3>
<p>No. Night customers averaged {F['day_halo']['night_pre']:.2f} day orders in the 8 weeks before launch and {F['day_halo']['night_post']:.2f} after. Other customers went from {F['day_halo']['other_pre']:.2f} to {F['day_halo']['other_post']:.2f}. The difference is {neg(f"{halo['diff']:.3f}")} orders (95% interval {neg(f"{halo['lo']:.3f}")} to {neg(f"{halo['hi']:.3f}")}). People chose to order at night, so this is a comparison, not an experiment.</p>
<h3>Forecast of night orders, 23 November to 20 December 2026</h3>
{C.forecast(Q['history'], Q['as_run']['daily'], Q['plan']['daily'])}
{table(["Scenario", "Orders a night", "Four weeks", "80% range"], [[n, f"{Q[k]['total']['mean']/28:.0f}", f"{Q[k]['total']['mean']:,.0f}", f"{Q[k]['total']['lo']:,.0f} to {Q[k]['total']['hi']:,.0f}"] for n, k in (("Nights continue as they are", "as_run"), ("Everyone pays ₹25, four cities", "fee_all"), ("This plan, if exactly 90% of demand stays", "plan"))], (1, 2, 3))}
<p>The forecast is a plain average of recent nights: the last 14 for the first row and the last 28 for the others, because the group that paid shows no trend. On weeks it had not seen, it was off by {bt[0]['mape']:.1f}% on average, better than weekday patterns or trends. These weeks have now passed, so the first step is to compare it with what happened.</p>
<p>The range for the plan covers night-to-night variation only. If no orders moved it would get about {Q['plan']['total']['mean'] / .9 * .75:,.0f} orders in all, and if all did, {Q['plan']['total']['mean'] / .9:,.0f}.</p>
<h3>Ask the data</h3>
<p>The dashboard has a chat page. It turns a question into a query from a fixed list of measures and filters, so it cannot make up a number. The line above each answer says what was counted, and the query is there to read. For example, "night margin per order by city" runs:</p>
<pre>{H.escape(ask_sql("night margin per order by city"))}</pre></section>"""

ai = f"""<section><h2>AI judgment</h2>
<h3>Where it helped</h3>
<p>Claude, working in Claude Code, profiled the data, wrote the SQL, statistics, tests and dashboard, and drafted this report. It looked at every column early, which is how the 6-hour refund offset surfaced.</p>
<h3>How we checked it</h3>
<p>Twenty-two separate AI agents went over the work, and automated tests compare every answer here with its query. The checkers were AI too, so they may share blind spots. Their findings are in the <a href="{REPO}/checks/README.md">checks folder</a>.</p>
{table(["What the agents did", "Result"], [
 ["Answered the 12 questions from the raw files without seeing our answers", "All 12 match"],
 ["Repeated the experiment analysis", "Same effects and conclusion"],
 ["Reviewed the plan as a sceptical finance lead", "The sums were right, but the plan changed"],
 ["Recomputed the finished report, and tested the dashboard and chat, in six rounds", "The headline numbers held. A mislabelled column, a faulty stop rule, wrong sentences and many chat errors were found and fixed"]])}
<h3>Where it was wrong: it ranked the wrong city first</h3>
<p>The first cleaning code took the 13 city spellings from a printed table. Two of them, <code>'bengaluru '</code> and <code>'hyderabad '</code>, end in a space that does not show in print. So {spaced:,} rows matched no city.</p>
<p>Nothing raised an error. Question 2 simply came back with Mumbai first, and Bengaluru short by {lakh(float(imp['City mapped without trimming spaces']['correct']) - float(imp['City mapped without trimming spaces']['wrong']))}. The clue was a fifth city with no name. The code now trims every spelling, and a test fails if any row has no city.</p>
<h3>Two more mistakes</h3>
<p>The first plan kept four stores in both Bengaluru and Mumbai. Their combined total was positive, which hid Mumbai losing ₹{-fee['Mumbai']['margin_total']:,.0f}. The finance reviewer caught it, and that led to the three-store plan.</p>
<p>The chat answered questions it had not understood. Asked "What share of orders are night orders?", it ignored "share" and gave a count. In a later check, 53 of 258 new questions still got the wrong kind of answer, and in the last one 9 of 152 did. Those are fixed and are now tests, but it can still misread unusual wording.</p>
{f'<p class="m">{links}</p>' if links else ''}</section>"""

FONT = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Newsreader:opsz,wght@6..72,200..500&family=Inter+Tight:wght@400..700&display=swap">'


def pdf(name, title, body):
    chrome = next((p for p in ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", shutil.which("google-chrome"), shutil.which("chromium")] if p and Path(p).exists()), None)
    if not chrome:
        raise SystemExit("Chrome or Chromium is needed to print the PDF.")
    with tempfile.TemporaryDirectory() as t:
        page = Path(t) / "r.html"
        page.write_text(f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{title}</title>{FONT}<style>{CSS}</style></head><body>{body}</body></html>')
        subprocess.run([chrome, "--headless=new", "--disable-gpu", f"--user-data-dir={t}/p", "--no-pdf-header-footer", "--virtual-time-budget=8000",
                        f"--print-to-pdf={ROOT}/docs/{name}", page.as_uri()], check=True, capture_output=True, timeout=90)


if __name__ == "__main__":
    pdf("zippto_night_owl_report.pdf", "Zippto Night Owl: are late-night orders making or losing money?", memo + quality + unit + twelve + exp + plan + bonus + ai + appendix)
    pdf("cfo_memo.pdf", "Zippto Night Owl: CFO memo", memo)
