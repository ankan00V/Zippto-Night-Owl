"""Build docs/zippto_night_owl_report.pdf and docs/cfo_memo.pdf. Results are read from outputs/ and the cleaned database."""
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

def ask_sql(q): return ask.to_sql(ask.parse_rules(q)[0]).replace("\n", " ")

CSS = """
@page {size: A4; margin: 14mm 16mm 13mm; @bottom-right {content: counter(page); font: 9pt 'Inter Tight'; color: #5F6472}}
* {box-sizing: border-box} html {-webkit-print-color-adjust: exact; print-color-adjust: exact}
body {font: 400 9.4pt/1.45 'Inter Tight', sans-serif; letter-spacing: -.006em; color: #0B0B0F; margin: 0}
h1, h2 {font-family: Newsreader, serif; font-weight: 330; letter-spacing: -.035em; line-height: 1.02; text-wrap: balance}
h1 {font-size: 27pt; margin: 0} h2 {font-size: 22pt; margin: 0 0 6pt}
h3 {font-size: 10.6pt; font-weight: 600; margin: 11pt 0 2pt; break-after: avoid}
p {margin: 0 0 6pt} .m, .cap {color: #5F6472} section {break-before: page} .tight table {line-height: 1.25} .tight td {padding-top: 2.3pt; padding-bottom: 2.3pt} .tight h3 {margin-top: 7pt} .tight p {margin-bottom: 4pt}
.banner {color: #fff; background: #0A1450 SKYB center/cover; padding: 14pt 16pt 15pt; margin: 0 0 10pt} .banner p {margin: 0 0 6pt; font-size: 9pt; color: #DCE4FF} .banner h1 {max-width: 62%}
.chart {color: #fff; background: #0A1450 SKYC center/100% 100%; padding: 14pt 0 0; margin: 0 0 3pt; position: relative} .chart h2 {margin: 0 16pt 4pt; max-width: 52%; font-size: 24pt} .chart p {margin: 0 16pt; max-width: 46%; color: #DCE4FF} .chart svg {display: block; margin-bottom: -1.5pt; position: relative; background: linear-gradient(transparent 92%, #fff 92%)}
.two {display: grid; grid-template-columns: 1fr 1fr; gap: 18pt} .two > * {min-width: 0}
table {border-collapse: collapse; width: 100%; margin: 4pt 0 9pt; font-size: 8.8pt; line-height: 1.34}
th {text-align: left; font-weight: 500; color: #5F6472; border-bottom: .8pt solid #0B0B0F; padding: 2.5pt 8pt 2.5pt 0; vertical-align: bottom}
td {border-bottom: .6pt solid #E3E5EA; padding: 3.2pt 8pt 3.2pt 0; vertical-align: top} tr {break-inside: avoid}
a {color: #1B48E8; text-decoration: none} .n {text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; padding-left: 8pt} .n + td:not(.n), .n + th:not(.n) {padding-left: 12pt}
ol, ul {margin: 0 0 6pt; padding-left: 15pt} li {margin-bottom: 2.5pt}
b {font-weight: 600} code {font: 8pt/1.35 Menlo, monospace} pre {font: 7.4pt/1.38 Menlo, monospace; background: #F4F5F8; padding: 6pt 8pt; white-space: pre-wrap; margin: 2pt 0 8pt; break-inside: avoid}
.memo {font-size: 9.5pt; line-height: 1.42} .memo h3 {margin-top: 9pt} .memo p {margin-bottom: 5pt} .memo li {margin-bottom: 2pt} .cap {font-size: 8.8pt; margin: 2pt 0 3pt !important}
.q {break-inside: avoid} .q h3 {margin: 5pt 0 1pt; font-size: 8.8pt; line-height: 1.3} .q h3 span {font-weight: 400} .q pre {margin-bottom: 3pt; font-size: 6.9pt; line-height: 1.3; padding: 4pt 8pt}
"""
IMG = lambda n: "url(data:image/jpeg;base64," + base64.b64encode((ROOT / f"docs/assets/{n}.jpg").read_bytes()).decode() + ")"
CSS = CSS.replace("SKYB", IMG("sky_banner")).replace("SKYC", IMG("sky_chart"))

b0, b2, b3 = B[0], B[2], B[3]
memo = f"""<div class="memo">
<div class="banner"><p>Zippto Night Owl. Memo to the CFO, 22 December 2026. Covers 28 September to 22 November.</p>
<h1>Nights lose money. Close them in two cities, and run fewer stores in the other two.</h1></div>
<h3>Decision</h3>
<ol><li><b>End free night delivery now.</b> Every customer pays the ₹25 night fee.</li>
<li><b>Stop nights in Gurugram and Hyderabad.</b> Even with the fee, their four stores each would lose {lakh(gh['loss_with_fee'])} every 8 weeks. Two stores each would lose {lakh(-OPT[GH, 2]['none_move'])} if no order moved, and earn only {lakh(OPT[GH, 2]['all_move'])} if all did. Look again if the trial shows orders move.</li>
<li><b>Try three night stores each in Bengaluru and Mumbai, not four.</b> Run it for 4 weeks.</li></ol>
<p>The first can start today. The other two should wait until Finance confirms the first two risks below.</p>
<p>Nights lost {lakh(-F['actual_total'])} in 8 weeks. If 90% of orders stay, our assumption, this plan earns {lakh(keep[.9]['margin'])}. Four stores each would earn {lakh(o4['all_move'])}. If no customer switches store, three earn {lakh(o3['none_move'])}. So going from four to three risks about ₹{round(o4['all_move'] - o3['none_move'], -3):,.0f} to gain up to {lakh(o3['all_move'] - o4['all_move'])}.</p>
<h3>Evidence</h3>
<p><b>1. Too few orders to pay for the store.</b> A night order loses ₹{abs(N['margin']):.2f}. A day order makes ₹{D['margin']:.2f}. Running a night store costs ₹2,300 a night, which is ₹{-N['store']:.0f} an order at the current volume. With everyone paying ₹25, a store needs about 37 orders a night. Only Bengaluru clears that with four stores.</p>
<p><b>2. Free delivery does not pay for itself.</b> In a random test on 42,000 users it raised night orders by {pct(E['orders_per_user']['lift'])} over 8 weeks. The effect faded from {pct(X['weekly'][0]['lift'], 0, True)} in launch week to nothing we can measure in week 16. It needed {X['breakeven_lift']:.0f}% to cover the lost fee.</p>
<div class="two"><div><p class="cap">Night orders per store if all pay ₹25, four stores each</p>{C.breakeven(F['fee_for_all'])}</div>
<div><p class="cap">Extra night orders from free delivery, by week, 95% interval</p>{C.lift(X['weekly'], E['orders_per_user']['lift'])}</div></div>
<p><b>3. The night habit is real, but it stays at night.</b> Growth is right that {ans[8]['rows'][0]['night_repeat_rate_pct']:.0f}% of night customers came back at night. But they did not start ordering more by day ({neg(f"{halo['diff']:.2f}")} orders each over 8 weeks against other customers, 95% interval {neg(f"{halo['lo']:.2f}")} to {neg(f"{halo['hi']:.2f}")}).</p>
<h3>Risks</h3>
<ul><li><b>The cost sheet is generous.</b> It charges us only 22% of each promo discount and ignores refunds. If Zippto pays discounts in full, the plan still earns {lakh(b2['three90'])}. If refunded orders are also a total loss, it loses {lakh(-b3['three90'])}, and we should not run it.</li>
<li><b>The saving may be smaller.</b> We assume the whole ₹2,300 stops when a store closes, but some may be staff and rent. Closing the two cities pays only if at least ₹{P3['saving_needed_gh']:,.0f} of it stops. The whole plan needs ₹{P3['saving_needed_plan']:,.0f}.</li>
<li><b>Customers may react worse than we expect.</b> We have never closed a night store or taken a free perk away. The plan loses money if orders in the two cities fall below {P3['breakeven_pct_of_actual']:.0f}% of today's.</li>
<li><b>The data stops on 22 November</b> and looks too steady. Orders did not move on Dussehra or Diwali. The data team should confirm the extract and add the weeks since.</li></ul>
<p><b>When to stop.</b> After 4 weeks, look at orders per store per night. <b>Bengaluru:</b> at {math.ceil(P3['crossover'][BM]):.0f} or more, keep three stores. Below that, go back to four. Below {b0['breakeven']:.0f}, close. <b>Mumbai:</b> at {b0['breakeven']:.0f} or more, keep three. Below that, close. If Zippto pays discounts in full, close below {b2['breakeven']:.0f} in both cities and otherwise keep three. Within 2 orders of a line, run 4 more weeks.</p>
{f'<p class="m">{links}</p>' if links else ''}
</div>"""

dq = CSVS["dq_log"]
fm = lambda m, v: inr(float(v)) if "rupees" in m else f"{float(v):.2f}%" if "%" in m else f"{float(v):,.0f}"
quality = f"""<section><h2>Data quality: {int(CSVS['dq_waterfall'][0]['rows_after']):,} raw rows became {int(CSVS['dq_waterfall'][-1]['rows_after']):,} delivered orders</h2>
<p>Each fix below is one step in <code>sql/01_clean.sql</code>. Automated tests check that every row is accounted for. GMV means the value of the goods ordered, before discounts.</p>
<h3>Rows before and after</h3>
{table(["Step", "Change", "Rows left"], [[r['stage'], "" if r['change'] == '0' else f"−{abs(int(r['change'])):,}", f"{int(r['rows_after']):,}"] for r in CSVS['dq_waterfall']], (1, 2))}
<h3>Every issue, rows affected and the fix</h3>
{table(["Issue", "Raw rows", "Fix"], [[r['issue'], f"{int(r['rows_affected']):,}", H.escape(r['fix'])] for r in dq], (1,))}
<h3>What each mistake would have done to an answer</h3>
{table(["If left unfixed", "Number affected", "Would read", "Correct"], [[r['if_left_unfixed'], r['metric'].replace(', rupees','').replace(', %',''), fm(r['metric'], r['wrong']), fm(r['metric'], r['correct'])] for r in CSVS['dq_impact']], (2, 3))}
<h3>The decision that mattered most: which clock a refund uses</h3>
<p>Every refund row is stamped exactly 6 hours after its order. Sorted by its own time, a refund for a 9 PM order looks like a 3 AM event. That puts the night refund rate at {refund_wrong:.2f}%. Tied back to the original order, it is {refund_right:.2f}%. The link needs care too: the organisers' question sheet says refunds are linked by <code>order_id</code>, but they carry an <code>-R</code> suffix, so a direct join matches nothing and raises no error.</p>
<p><b>How we know the time fix is right.</b> Some orders were written by both systems. After adding 5 h 30 min to the UTC copy, the two agree to the second every time. Both systems also show the same pattern of orders through the day.</p></section>"""

band = {}
for r in F["band_city"]:
    band[r["hour_band"] if isinstance(r["hour_band"], str) else "All hours", r["city"] if isinstance(r["city"], str) else "All"] = r["margin"]
cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
steps = lambda r: [("22% of|GMV", r["goods"]), ("Promo|share", r["discount"]), ("Delivery|fee", r["fee"]), ("Rider", r["rider"]), ("Packing", r["packaging"])] + ([("Night|store", r["store"])] if r["store"] < -1 else [])
unit = f"""<section><div class="chart"><h2>Are night orders margin-positive? Not in any city</h2><p>Contribution margin per order by hour, since launch.</p>{C.hours(F['by_hour'], N['margin'], D['margin'])}</div>
<h3>How the margin is built, per order</h3>
<div class="two"><div>{C.walk(steps(N), "Night")}</div><div>{C.walk(steps(D), "Day")}</div></div>
<p>Net revenue is 22% of GMV after discount, plus the delivery fee. We then take off the rider cost for that hour, ₹7 packaging, and for night orders the store. The store cost is ₹2,300 for each of 16 night stores on each of 56 nights, or {lakh(16*56*2300)}. Every one of those 896 store-nights had orders, so none is hidden. The bars are rounded, so they may not add up exactly.</p>
<p>Before the store cost a night order earns ₹{N['before_store']:.2f}. So the problem is volume, not the order itself. Baskets are smaller at night (₹{ans[4]['rows'][0]['aov']:.0f} against ₹{ans[4]['rows'][1]['aov']:.0f}), riders cost ₹58 instead of about ₹35, and half of customers pay no fee.</p>
<h3>Margin per order by hour band and city, in rupees</h3>
{table(["Hour band"] + cities + ["All cities"], [[k] + [neg(f"{band[k, c]:.2f}") for c in cities + ["All"]] for k in ["00-04 Night", "06-11 Morning", "11-16 Midday", "16-22 Evening", "22-24 Late", "All hours"]], (1, 2, 3, 4, 5))}
<p>Night margin before store cost is nearly the same in all four cities. What differs is orders per store: Bengaluru and Mumbai run at about twice the volume of Gurugram and Hyderabad. No orders were placed between 04:00 and 06:00.</p></section>"""

def full(a):
    r = a["rows"]
    if a["n"] == 2:
        return "<br>".join(f"{x['rank']}. {x['city']} ₹{x['net_gmv']:,.2f}" for x in r)
    return H.escape(a["answer"])
twelve = f"""<section><h2>The 12 business questions</h2><p>Night is 00:00 to 04:00 IST. Since launch means orders placed from 28 September 2026. Each answer is printed again below with the query that produced it. The files are in <code>sql/questions/</code>.</p>
{table(["", "Question", "Answer", "Query"], [[a['n'], H.escape(a['question']), f"<b>{full(a)}</b>", f"<code>q{a['n']:02d}.sql</code>"] for a in A])}
<h3>Notes on reading these</h3>
<ul><li><b>Question 5.</b> Night looks more punctual because it promises 15 minutes and day promises 10. Held to 10 minutes, night would score {ot['night']['within_10']:.1f}%, against {ot['day']['within_10']:.1f}% for day.</li>
<li><b>Question 7.</b> Gurugram is close behind at {C.rupee(ans[7]['rows'][1]['margin_per_order'], 2)}. Hyderabad stays worst however discounts and refunds are treated.</li>
<li><b>Question 9.</b> Refunds count against the order they reverse. By the refund's own timestamp, night would read {refund_wrong:.2f}%.</li>
<li><b>Question 10.</b> Counted on all raw rows. {test_dups} of them are test orders, so removing test orders first gives {ans[10]['rows'][0]['duplicate_rows_removed'] - test_dups:,}.</li>
<li><b>Question 12.</b> The lift is an 8-week average of an effect that faded week by week. See the experiment section.</li></ul>
<h3>The queries</h3><p>They run on the cleaned tables built by <code>sql/01_clean.sql</code> and <code>sql/02_margin.sql</code>.</p>
{"".join(f'<div class="q"><h3>{a["n"]}. <span>{H.escape(a["question"])}</span> {full(a).replace("<br>", "; ")}</h3><pre>{H.escape(a["sql"])}</pre></div>' for a in A)}</section>"""

cum = {g: [100 * r[1] / X["users"][k] for r in con.execute("""SELECT w, sum(count(*)) OVER (ORDER BY w) FROM (SELECT customer_id, min(week) AS w FROM fct_orders
        WHERE daypart='night' AND experiment_group=? GROUP BY 1) GROUP BY w ORDER BY w""", [g]).fetchall()] for g, k in (("free_delivery", "free"), ("control", "control"))}
val = {"orders_per_user": lambda v: f"{v:.3f}", "conversion": lambda v: pct(100 * v), "frequency": lambda v: f"{v:.2f}", "day_orders": lambda v: f"{v:.3f}"}
g2 = lambda k: val.get(k, lambda v: f"₹{v:.2f}")
bal = X["balance"]
late, nn = X["last_two_weeks"], X["day_margin_never_night"]
exp = f"""<section><h2>Free delivery gave an early burst, not a lasting habit</h2>
<p><b>Our call: stop free night delivery.</b> It raised night orders by {pct(E['orders_per_user']['lift'])}, but needed {X['breakeven_lift']:.0f}% to pay for itself. From 28 September, {X['users']['free']:,} users got free night delivery and {X['users']['control']:,} paid ₹25. We compare everyone assigned, ordering or not.</p>
<h3>Was the split fair?</h3>
<p>Yes, with two small blemishes. Group sizes fit a 50/50 split (p = {X['srm_p']:.2f}) and the city mix matches (p = {X['city_p']:.2f}). Before launch the groups ordered equally often ({bal[0]['free']:.3f} and {bal[0]['control']:.3f} orders each, p = {bal[0]['p']:.2f}). Two traits differ slightly more than chance should allow: days since sign-up ({bal[3]['free']:.0f} and {bal[3]['control']:.0f}, p = {bal[3]['p']:.3f}) and the share who ordered in the 8 weeks before launch ({pct(100*bal[4]['free'])} and {pct(100*bal[4]['control'])}, p = {bal[4]['p']:.3f}). Adjusting for sign-up date, past orders and city leaves the lift at {pct(X['adjusted']['lift'])}, so neither explains the result. Past orders barely predict night orders (correlation {X['cuped']['night_orders']['corr']:.2f}), so using them to sharpen the estimate changes nothing.</p>
<h3>What changed</h3>
{table(["Measure, weeks 9 to 16", "Free", "Control", "Change", "95% interval", "p-value"], [[("<b>Primary:</b> n" + e['metric'][1:]) if i == 0 else e['metric'], g2(e['key'])(e['free']), g2(e['key'])(e['control']), pct(e['lift'], 1, True), f"{pct(e['lift_lo'], 1, True)} to {pct(e['lift_hi'], 1, True)}", pv(e.get('p_holm', e['p']))] for i, e in enumerate(X['effects'])], (1, 2, 3, 4, 5))}
<p class="m">Intervals treat each user as one unit, since one person's orders are related. The first row is the primary measure. The other seven p-values are raised to allow for testing seven things at once (Holm's method), which is why three of them read the same. Frequency compares only people who ordered, so it describes rather than proves. Resampling the users instead gives the first row an interval of {pct(X['bootstrap_lift_ci'][0], 1, True)} to {pct(X['bootstrap_lift_ci'][1], 1, True)}.</p>
<div class="two"><div><h3>The lift faded week by week</h3>{C.lift(X['weekly'], E['orders_per_user']['lift'])}</div><div><h3>Control caught up on trying nights</h3>{C.conversion(cum['free_delivery'], cum['control'])}</div></div>
<p><b>Novelty.</b> The gap between groups shrank by {abs(X['novelty_slope']['diff']):.4f} orders per user each week (p &lt; 0.001). The first four weeks averaged {pct(X['early']['lift'], 1, True)}, the last four {pct(X['late']['lift'], 1, True)}, and the last two {pct(late['lift'], 1, True)}, which could be zero (interval {pct(late['lift_lo'], 1, True)} to {pct(late['lift_hi'], 1, True)}).</p>
<p><b>Money.</b> The free group earned ₹{-E['night_margin_user']['diff']:.2f} less night margin per user before store costs. To break even, the lift had to reach {X['breakeven_lift']:.0f}%.</p>
<h3>Could this result be wrong?</h3>
<ul><li><b>Growth's best counter-argument.</b> The free group also earned ₹{X['cuped']['day_margin']['diff']:.2f} more day margin per user after adjusting for past behaviour (p = {X['cuped']['day_margin']['p']:.3f}). But users who never ordered at night, and so never used the offer, show the same gain (₹{nn['diff']:.2f}). That points to chance. Even if we count it in full, free delivery still loses ₹{-X['cuped']['all_margin']['diff']:.2f} per user.</li>
<li><b>Total margin is less certain than night margin.</b> The all-day loss has p = {E['all_margin_user']['p']:.3f} alone and {E['all_margin_user']['p_holm']:.3f} after correction. The night loss is clear (p &lt; 0.001).</li>
<li><b>Shared stores.</b> Both groups use the same riders. Free orders could have slowed control orders, but on-time rates match ({pct(F['_ot']['free_delivery'])} and {pct(F['_ot']['control'])}).</li>
<li><b>Only two prices were tried.</b> We know ₹0 against ₹25. We do not know ₹35, or how users react when a perk is taken away.</li></ul></section>"""

bt = sorted(Q["backtest"], key=lambda r: r["mape"])
SHORT = dict(zip([b["basis"] for b in B], ["Cost sheet", "Refunds lose their 22%", "Discounts paid in full", "Discounts in full, refunds a total loss"]))
plan = f"""<section class="tight"><h2>What to do, and how sure we are</h2>
<p>These figures use the control group, who paid ₹25, scaled up to all users in each city. All totals cover 8 weeks.</p>
<h3>Each step of the plan, and what it is worth</h3>
{C.ladder([("Nights as run", F['actual_total']), ("All pay ₹25, four cities", sum(fee[c]['margin_total'] for c in cities)), ("Close Gurugram and Hyderabad", b0['four']), ("Three stores each, 90% kept", keep[.9]['margin'])])}
<h3>Four stores per city, everyone pays ₹25</h3>
{table(["City", "Orders per store per night", "Break-even", "Result", "95% interval", "Fee needed to break even"], [[c, f"{fee[c]['orders_per_store_night']:.1f}", f"{fee[c]['breakeven_orders']:.1f}", inr(fee[c]['margin_total']), f"{inr(fee[c]['lo'])} to {inr(fee[c]['hi'])}", f"₹{fee[c]['breakeven_fee']:.0f}"] for c in cities], (1, 2, 3, 4, 5))}
<p>Mumbai is a coin flip. Gurugram and Hyderabad would need a fee of about ₹70, even if no customer left over it.</p>
<h3>How many night stores should stay open?</h3>
{table(["Night stores in each city", "If no order moves", "If 90% stay", "If all move", "Orders per store at 90%"], [[f"{' and '.join(o['cities'])}, {o['stores']}", lakh(o['none_move']), lakh(o['keep90']) if o['keep90'] is not None else "", lakh(o['all_move']) if o['stores'] < 4 else "", " and ".join(f"{v:.0f}" for v in o['load90'].values()) if o['load90'] else ""] for o in F['options']], (1, 2, 3, 4))}
<p><b>Three, not four, in Bengaluru and Mumbai.</b> Three stores earn more as long as at least {P3['beats_four_above']:.0f}% of orders stay. <b>Not two yet.</b> Two or one could earn more, but only if stores can handle it. At 90%, two stores in Bengaluru would each average {OPT[BM, 2]['load90']['Bengaluru']:.0f} orders a night, and the busiest night any store has had is {max(busiest.values())}. If three hold up, two is the next test.</p>
<p><b>None in Gurugram and Hyderabad.</b> Three stores each lose money even if every order moves. Two would earn {lakh(OPT[GH, 2]['keep90'])} at 90%, but lose {lakh(-OPT[GH, 2]['none_move'])} if no order moves. That is a poor bet until the trial shows that orders move. If they do, two stores or one is worth testing. With four open, the most any store there has had in a night is {max(busiest['Gurugram'], busiest['Hyderabad'])}, so its limit is unknown.</p>
<h3>Bengaluru and Mumbai under stricter accounting</h3>
{table(["Accounting", "As run, half free", "Four stores, all pay", "Three, no order moves", "Three, 90% stay", "Break-even orders"], [[SHORT[b['basis']], lakh(b['actual_bm']), lakh(b['four']), lakh(b['three75']), lakh(b['three90']), f"{b['breakeven']:.0f}"] for b in B], (1, 2, 3, 4, 5))}
<p><b>Will orders move?</b> Probably. A customer's next night order comes from the same store {F['same_store_pct']:.0f}% of the time, which is what chance gives with four stores. Busy stores also keep up: {F['load'][-1]['on_time']:.1f}% on time with 50 or more orders, {F['load'][0]['on_time']:.1f}% with under 25.</p>
<p><b>Could closing two cities be a mistake?</b> Their night customers also spend by day, worth {lakh(gh['day_margin'])} in margin over 8 weeks. They would have to cut that by {gh['cut_needed_pct']:.0f}% to cancel the saving. Track it for 4 weeks after closing, and look again if it falls more than 10%.</p>
</section>"""

bonus = f"""<section><h2>Bonus: day orders, a four-week forecast, and a chat over the data</h2>
<h3>Do night users order more during the day too?</h3>
<p>No. Night customers averaged {F['day_halo']['night_pre']:.2f} day orders in the 8 weeks before launch and {F['day_halo']['night_post']:.2f} in the 8 weeks after. Other customers went from {F['day_halo']['other_pre']:.2f} to {F['day_halo']['other_post']:.2f}. The difference is {neg(f"{halo['diff']:.3f}")} orders (95% interval {neg(f"{halo['lo']:.3f}")} to {neg(f"{halo['hi']:.3f}")}). Night orders do not lift day orders, and do not eat into them much either. Customers chose to order at night, so this is a comparison and not an experiment.</p>
<h3>Night orders for the four weeks after the data ends, 23 November to 20 December 2026</h3>
{C.forecast(Q['history'], Q['as_run']['daily'], Q['plan']['daily'])}
{table(["Scenario", "Orders a night", "Four weeks", "80% range"], [[n, f"{Q[k]['total']['mean']/28:.0f}", f"{Q[k]['total']['mean']:,.0f}", f"{Q[k]['total']['lo']:,.0f} to {Q[k]['total']['hi']:,.0f}"] for n, k in (("Nights continue as they are", "as_run"), ("Everyone pays ₹25, four cities", "fee_all"), ("This plan, if exactly 90% of demand stays", "plan"))], (1, 2, 3))}
<p>The plan's range covers night-to-night variation only. If no order moved the plan would get about {Q['plan']['total']['mean'] / .9 * .75:,.0f} orders, and if all did, {Q['plan']['total']['mean'] / .9:,.0f}. These four weeks have now passed, so the first step is to compare the forecast with what happened.</p>
<p>The model is a plain average: the last 14 nights for the first row, and the last 28 for the other two, because the group that paid shows no trend. It predicted unseen weeks with {bt[0]['mape']:.1f}% average error, better than weekday patterns ({[b for b in bt if '14 nights' in b['model'] and 'Weekday' in b['model']][0]['mape']:.1f}%) and trend models (up to {bt[-1]['mape']:.1f}%). That is about what random variation alone would give ({Q['noise_floor']:.1f}%). In the back-test, {round(Q['band_coverage'] * 63 / 100)} of 63 checks on 28 nights fell inside the 80% range, so the range is slightly wide. Orders did not react to Dussehra or Diwali, so the model has no festival effect to learn.</p>
<h3>Ask the data</h3>
<p>The dashboard has a chat page. A question is turned into a fixed set of measures and filters, and those become a query you can read. The chat cannot write its own SQL or invent a number. A line above each answer says exactly what was counted. It names words it could not use, and turns down questions about causes or the future.</p>
{table(["You type", "It runs"], [[q, f"<code>{H.escape(ask_sql(q))}</code>"] for q in ("night margin per order by city", "on time % in Mumbai at night by week")])}</section>"""

ai = f"""<section class="tight"><h2>AI judgment: where it helped, how it was checked, where it was wrong</h2>
<h3>Where AI helped</h3>
<p>Claude, working in Claude Code, profiled the data, wrote the SQL, statistics, tests and dashboard, and drafted this report. Its biggest gain was breadth: it profiled every column early, which is how the 6-hour refund offset surfaced.</p>
<h3>How it was checked</h3>
{table(["Check", "Result"], [
 ["Rules the cleaned data must obey, such as every refund finds its order and city matches the store's city", "All pass, run automatically with <code>pytest</code>"],
 ["A second AI agent answered the 12 questions from the raw files, in pandas, without seeing this work", "All 12 answers match"],
 ["A third repeated the experiment analysis the same way", "Same effects and conclusion, with intervals within 0.1 points. It also found the second imbalance reported above"],
 ["A fourth was told to refute the business case as a hostile finance reviewer", "The arithmetic held. The recommendation changed, see below"],
 ["Dashboard filters compared with direct queries, and pages opened in a browser", "Numbers match. The browser check caught a chart drawn twice"],
 ["Three more took the finished work: one recomputed it, one tested the dashboard, one read it as a judge", "The headline numbers held. Three smaller labels or counts, the argument and the chat needed fixing"],
 ["Three more checked those fixes", "They found a mislabelled column, a stop rule that could miss a failed trial, and more chat errors"],
 ["Two more attacked the fixed version", "The headline numbers held. The stop rule was wrong for one accounting case, and 53 of 258 new chat questions got an answer to a different question. Both were corrected"]])}
<p>The checkers were also AI, so shared blind spots are possible. The findings of all eleven, and the scripts of the first three, are in the <code>checks</code> folder. {links}</p>
<h3>Where it was wrong</h3>
<p><b>It ranked the wrong city first.</b> The first version of the cleaning code listed the 13 city spellings by reading a printed table. Two of them, <code>'bengaluru '</code> and <code>'hyderabad '</code>, end in a space that a printed table does not show. {spaced:,} rows matched no city. The join raised no error, and question 2 came back with Mumbai first and Bengaluru short by {lakh(float(imp['City mapped without trimming spaces']['correct']) - float(imp['City mapped without trimming spaces']['wrong']))}. The clue was a fifth, nameless city in the results. The fix trims and lower-cases every spelling, and a test now fails if any row has no city or disagrees with its store.</p>
<p><b>It recommended the wrong plan.</b> The first draft kept all four night stores in both Bengaluru and Mumbai. The combined total was positive, and that hid Mumbai losing ₹{-fee['Mumbai']['margin_total']:,.0f}. The reviewer also asked why fewer stores had been considered only in the weak cities. That question produced the three-store plan. The second draft then claimed three stores beat four in every case. They do not if fewer than {P3['beats_four_above']:.0f}% of orders stay. It also left out two-store options that its own model scored higher. Page 7 now shows them all.</p>
<p><b>It over-built the forecast.</b> Its first model used weekday effects and separate trends for each group. In the back-test it lost to a plain average, so the plain average is what we use.</p>
<p><b>It said the data had no festivals.</b> A draft of the memo listed "no festivals" as a risk. The eight weeks include Dussehra (20 October) and Diwali (8 November). Checking those dates showed something more useful: orders did not move on either, which is now a risk in the memo.</p>
<p><b>Its chat answered questions it had not understood.</b> Asked "What share of orders are night orders?", it dropped the word "share" and gave a count. That took three rounds to bring under control. It can still misread a question, so the line above every answer says exactly what was counted. Of the 12 business questions, it answers nine and points to the right page for the other three.</p>
<p>None of these mistakes raised an error. Each was caught only because someone, or some agent, went looking.</p></section>"""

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
    pdf("zippto_night_owl_report.pdf", "Zippto Night Owl: are late-night orders making or losing money?", memo + quality + unit + twelve + exp + plan + bonus + ai)
    pdf("cfo_memo.pdf", "Zippto Night Owl: CFO memo", memo)
