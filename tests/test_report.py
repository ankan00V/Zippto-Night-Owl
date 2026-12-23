"""The PDFs say what the queries say. Each query is run again here and its result is looked for in the report text."""
import json
import re
import sys
from pathlib import Path
import duckdb
import pytest
from pypdf import PdfReader
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from pipeline import DB

squash = lambda s: re.sub(r"\s+", "", s)


@pytest.fixture(scope="module")
def report():
    pages = PdfReader(ROOT / "docs/zippto_night_owl_report.pdf").pages
    return [squash(p.extract_text()).removeprefix(str(i)) for i, p in enumerate(pages, 1)]  # the page number is extracted first


def q(n):
    con = duckdb.connect(str(DB), read_only=True)
    return con.execute((ROOT / f"sql/questions/q{n:02d}.sql").read_text()).df().to_dict("records")


def rs(v): return ("−" if v < 0 else "") + f"₹{abs(v):,.2f}"
def by_part(n, col, f): return "Night {}, day {}".format(*(f(next(r[col] for r in q(n) if r["daypart"] == d)) for d in ("night", "day")))
def pc(v): return f"{v:.2f}%"


EXPECT = {
    1: lambda: [f"{q(1)[0]['delivered_orders']:,} orders"],
    2: lambda: [f"{r['rank']}. {r['city']} {rs(r['net_gmv'])}" for r in q(2)],
    3: lambda: ["{night_share_pct:.2f}% ({night_orders:,} of {all_orders:,})".format(**q(3)[0])],
    4: lambda: [by_part(4, "aov", rs)],
    5: lambda: [by_part(5, "on_time_pct", pc)],
    6: lambda: [by_part(6, "margin_per_order", rs)],
    7: lambda: [f"{q(7)[0]['city']}, {rs(q(7)[0]['margin_per_order'])} per night order"],
    8: lambda: ["{night_repeat_rate_pct:.2f}% ({repeat_customers:,} of {night_customers:,})".format(**q(8)[0])],
    9: lambda: [by_part(9, "refund_rate_pct", pc)],
    10: lambda: [f"{q(10)[0]['duplicate_rows_removed']:,} rows"],
    11: lambda: [f"{q(11)[0]['utc_rows']:,} rows"],
    12: lambda: ["Free delivery {:.4f}, control {:.4f}, lift +{:.2f}%".format(q(12)[0]["night_orders_per_user"], q(12)[1]["night_orders_per_user"], q(12)[0]["lift_vs_control_pct"])],
}


@pytest.mark.parametrize("n", EXPECT)
def test_answer_in_report_matches_query(report, n):
    page = next(p for p in report if p.startswith("The12businessquestions"))
    for want in EXPECT[n]():
        assert squash(want) in page, want


@pytest.mark.parametrize("n", EXPECT)
def test_printed_query_is_the_file(report, n):
    assert squash((ROOT / f"sql/questions/q{n:02d}.sql").read_text()) in "".join(report)


def test_memo_is_one_page_and_opens_the_report(report):
    memo = PdfReader(ROOT / "docs/cfo_memo.pdf").pages
    assert len(memo) == 1
    assert "MemototheCFO" in report[0] and "Whentostop" in report[0]


@pytest.mark.parametrize("module, heads", {
    "M1": ["Dataquality"], "M2": ["Howthemarginisbuilt", "Chargeeveryone", "Whatcouldchange"], "M3": ["The12businessquestions", "Appendix"],
    "M4": ["Freedeliverygave", "Howfartotrust"], "M6": ["ZipptoNightOwl.MemototheCFO"], "M7": ["AIjudgment"], "Bonus": ["Bonus"]}.items())
def test_readme_points_to_the_right_pages(report, module, heads):
    readme = (ROOT / "README.md").read_text()
    row = next(line for line in readme.splitlines() if line.startswith(f"| {module}"))
    listed = [int(n) for n in re.findall(r"\d+", row.split("|")[2])]
    assert listed == [next(i for i, p in enumerate(report, 1) if h in p[:400]) for h in heads]
    assert f"Full report, {len(report)} pages" in readme


def test_memo_break_even_uses_the_same_base_as_its_scenarios(report):
    """A straight line through the memo's 90% and 75% cases must reach zero at the share the memo names."""
    p3 = json.loads((ROOT / "outputs/economics.json").read_text())["plan3"]
    at = {r["keep"]: r["margin"] for r in p3["by_keep"]}
    zero = 75 - at[.75] * 15 / (at[.9] - at[.75])
    assert zero == pytest.approx(p3["breakeven_keep"], abs=.1)
    assert f"fewerthan{zero:.0f}%ofordersstay" in report[0]
