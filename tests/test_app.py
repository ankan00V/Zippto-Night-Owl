"""Every page renders, filters change the numbers, and the filtered numbers match direct SQL."""
import re
import sys
from pathlib import Path
import duckdb
import pytest
from streamlit.testing.v1 import AppTest
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "src")]
PAGES = ["overview", "experiment_page", "decision", "forecast_page", "ask_page", "answers", "quality"]


def run(page):
    return AppTest.from_file(str(ROOT / f"app/{page}.py"), default_timeout=60)


@pytest.mark.parametrize("page", PAGES)
def test_page_renders(page):
    assert not run(page).run().exception


def orders_shown(at):
    body = " ".join(str(getattr(h, "body", "") or getattr(h.proto, "body", "")) for h in at.get("html"))
    return int(re.search(r'Delivered orders</div><div class="v">([\d,]+)', body)[1].replace(",", ""))


@pytest.mark.parametrize("city,band,weeks,group", [
    ([], [], (9, 16), "Both groups"), (["Mumbai"], [], (9, 16), "Both groups"), ([], ["00-04 Night"], (9, 12), "Control"),
    (["Gurugram", "Hyderabad"], ["16-22 Evening", "22-24 Late"], (1, 16), "Free delivery")])
def test_filters_match_sql(city, band, weeks, group):
    at = run("overview").run()
    at.multiselect(key="f_city").set_value(city); at.multiselect(key="f_band").set_value(band)
    at.slider(key="f_week").set_value(weeks); at.selectbox(key="f_group").set_value(group); at.run()
    assert not at.exception
    w = [f"week BETWEEN {weeks[0]} AND {weeks[1]}"]
    if city: w.append("city IN (" + ",".join(f"'{c}'" for c in city) + ")")
    if band: w.append("hour_band IN (" + ",".join(f"'{b}'" for b in band) + ")")
    if group != "Both groups": w.append("experiment_group = '" + {"Control": "control", "Free delivery": "free_delivery"}[group] + "'")
    want = duckdb.connect().execute(f"SELECT count(*) FROM '{ROOT}/data/app/orders.parquet' WHERE " + " AND ".join(w)).fetchall()[0][0]
    assert orders_shown(at) == want


def test_impossible_filter_explains_itself():
    at = run("overview").run()
    at.multiselect(key="f_band").set_value(["00-04 Night"]); at.slider(key="f_week").set_value((1, 8)); at.run()
    assert not at.exception and "week 9" in at.info[0].value


def test_drill_down_city_to_store_to_orders():
    at = run("overview").run()
    at.selectbox(key="pick_None_Night").set_value("Hyderabad").run()
    at.selectbox(key="pick_Hyderabad_Night").set_value("SHYD02").run()
    assert not at.exception and at.header[1].value == "Store SHYD02, Hyderabad" and len(at.dataframe[0].value) == 1240


def test_simulator_reproduces_published_scenarios():
    import json, ui
    x = json.loads((ROOT / "outputs/economics.json").read_text())
    four = ui.simulate(25, {"Bengaluru": 4, "Mumbai": 4}).total.sum()
    assert four == pytest.approx(x["scenarios"][2]["margin"], abs=5)
    three = ui.simulate(25, {"Bengaluru": 3, "Mumbai": 3}, .9)
    assert three.total.sum() == pytest.approx(x["plan3"]["by_keep"][1]["margin"], abs=5)
    strict = ui.simulate(25, {"Bengaluru": 3, "Mumbai": 3}, .9, full_discount=True, refunds=True).total.sum()
    assert strict == pytest.approx(x["bases"][3]["three90"], abs=5)


@pytest.mark.parametrize("state", [{"d_city": "x' OR 1=1 --"}, {"d_city": "Mumbai", "d_store": "x' OR 1=1 --"}])
def test_made_up_drill_names_never_reach_a_query(state):
    at = run("overview")
    for k, v in state.items(): at.session_state[k] = v
    at.run()
    assert not at.exception and at.session_state["d_city"] is None and at.session_state["d_store"] is None


def test_one_city_in_the_filter_opens_its_stores():
    at = run("overview").run()
    at.multiselect(key="f_city").set_value(["Mumbai"]).run()
    assert not at.exception and at.header[1].value == "Margin per order, Mumbai stores"
    assert at.selectbox(key="pick_Mumbai_Night").options == ["SMUM00", "SMUM01", "SMUM02", "SMUM03"]


def test_back_buttons_return_to_the_level_above():
    at = run("overview").run()
    at.selectbox(key="pick_None_Night").set_value("Hyderabad").run()
    at.selectbox(key="pick_Hyderabad_Night").set_value("SHYD02").run()
    next(b for b in at.button if b.label == "All Hyderabad stores").click().run()
    assert at.header[1].value == "Margin per order, Hyderabad stores"
    next(b for b in at.button if b.label == "All cities").click().run()
    assert at.header[1].value == "Margin per order by city"


def test_a_changed_file_is_read_again(monkeypatch):
    """The host updates the code without a restart, so results must not be cached under their name alone."""
    import ui
    ui.results("forecast")
    now = ui.stamp()
    monkeypatch.setattr(ui, "stamp", lambda: now + 1)
    calls = []
    real = ui.json.loads
    monkeypatch.setattr(ui.json, "loads", lambda s: calls.append(1) or real(s))
    ui.results("forecast")
    assert calls


def test_strictest_count_still_beats_nights_as_they_ran():
    """The Decision page says so in words, so it has to stay true for every way of counting."""
    import json
    assert all(b["three90"] > b["actual_bm"] for b in json.loads((ROOT / "outputs/economics.json").read_text())["bases"])


def test_day_and_night_are_summed_up_separately():
    """Asked for the lowest by day and the highest by night, the chat has to name both, not one overall pair."""
    at = run("ask_page").run()
    at.chat_input[0].set_value("which city has the lowest daytime orders but highest nighttime").run()
    said = [m.value for m in at.markdown]
    assert not at.warning
    assert any(x.startswith("Day. ") and "Lowest: **Hyderabad**" in x for x in said) and any(x.startswith("Night. ") and "Highest: **Bengaluru**" in x for x in said)


def test_a_bare_rate_asks_which_one():
    at = run("ask_page").run()
    at.chat_input[0].set_value("which city has the lowest daytime rate but highest nighttime").run()
    assert any(m.value.startswith("Which rate do you mean?") for m in at.markdown)


def test_wide_tables_stack_on_a_phone():
    at = run("decision").run()
    tables = [b for h in at.get("html") if '<table class="t' in (b := str(getattr(h, "body", "") or getattr(h.proto, "body", "")))]
    assert tables and all('class="t stack"' in t for t in tables)
