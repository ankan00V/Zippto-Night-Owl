# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

"""Ask the data. A question becomes a small validated spec, and the spec becomes SQL.

The language step never writes SQL and never writes a number: it can only pick from the metrics,
groupings and filters below. Two ways to fill the spec:
  1. parse_rules(): keyword rules. No API key, no cost, always available.
  2. parse_claude(): Claude with a structured output, for looser phrasing. Used only if a key is set.
"""
import difflib
import re
import unicodedata
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, model_validator

CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
METRICS = {
    "orders": ("Orders", "count(*)", "int"),
    "night_share": ("Night share of orders", "100.0 * avg((daypart = 'night')::INT)", "pct"),
    "gmv": ("GMV", "sum(gmv)", "inr0"),
    "net_gmv": ("Net GMV", "sum(gmv - refund_gmv)", "inr0"),
    "aov": ("Average order value", "avg(gmv)", "inr2"),
    "margin_per_order": ("Contribution margin per order", "avg(margin)", "inr2"),
    "total_margin": ("Total contribution margin", "sum(margin)", "inr0"),
    "on_time": ("On-time rate", "100.0 * avg(on_time::INT)", "pct"),
    "refund_rate": ("Refund rate", "100.0 * sum(refund_gmv) / sum(gmv)", "pct"),
    "refund_value": ("Refunded value", "sum(refund_gmv)", "inr0"),
    "refunded_share": ("Share of orders refunded", "100.0 * avg((refund_gmv > 0)::INT)", "pct"),
    "refund_count": ("Orders refunded", "count(*) FILTER (refund_gmv > 0)", "int"),
    "repeat_rate": ("Repeat rate", None, "pct"),
    "customers": ("Customers who ordered", "count(DISTINCT customer_no)", "int"),
    "orders_per_customer": ("Orders per customer who ordered", "count(*) * 1.0 / count(DISTINCT customer_no)", "num"),
    "discount_per_order": ("Discount per order", "avg(discount)", "inr2"),
    "total_discount": ("Total discount", "sum(discount)", "inr0"),
    "delivery_minutes": ("Average delivery time", "avg(delivered_minutes)", "min"),
}
DIMS = {"city": "City", "daypart": "Day or night", "hour_band": "Hour band", "hr": "Hour", "week": "Week",
        "experiment_group": "Experiment group", "store_id": "Store", "promo_code": "Promo code",
        "since_launch": "Period"}
TOTALS = ("orders", "gmv", "net_gmv", "total_margin", "refund_value", "refund_count", "total_discount")  # can be divided by the number of days
Metric = Literal[tuple(METRICS)]
Dim = Literal[tuple(DIMS)]


class Spec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    metric: Metric
    group_by: list[Dim] = []
    cities: list[Literal["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]] = []
    daypart: Optional[Literal["night", "day"]] = None
    experiment_group: Optional[Literal["free_delivery", "control"]] = None
    hours: list[int] = []
    week_from: int = 9
    week_to: int = 16
    per_date: bool = False  # divide a total by the number of calendar days, for "orders per night"
    weeks: list[int] = []  # separate weeks, such as 9 and 16. Used instead of the range when set

    @model_validator(mode="after")
    def only_what_makes_sense(self):
        self.per_date = self.per_date and self.metric in TOTALS
        if self.metric == "night_share":
            self.daypart = None
            self.group_by = [d for d in self.group_by if d not in ("daypart", "hr", "hour_band")]
        return self


def to_sql(s: Spec) -> str:
    where = [f"week IN ({', '.join(str(int(w)) for w in s.weeks)})" if s.weeks else f"week BETWEEN {int(s.week_from)} AND {int(s.week_to)}"]
    if s.cities:
        where.append("city IN (" + ", ".join(f"'{c}'" for c in s.cities) + ")")
    if s.daypart:
        where.append(f"daypart = '{s.daypart}'")
    if s.experiment_group:
        where.append(f"experiment_group = '{s.experiment_group}'")
    if s.hours:
        where.append("hr IN (" + ", ".join(str(int(h)) for h in s.hours) + ")")
    dims = list(dict.fromkeys(s.group_by))[:2]
    cols = "".join(f"{d}, " for d in dims)
    order = "\nORDER BY " + (", ".join(dims) if any(d in ("week", "hr", "hour_band", "since_launch") for d in dims) else "value DESC") if dims else ""
    if s.metric == "repeat_rate":
        inner = f"SELECT {cols}customer_no, count(*) AS k\n  FROM orders\n  WHERE " + "\n    AND ".join(where) + f"\n  GROUP BY {cols}customer_no"
        g = f"\nGROUP BY {', '.join(dims)}" if dims else ""
        return f"SELECT {cols}100.0 * count(*) FILTER (k >= 2) / count(*) AS value, sum(k)::BIGINT AS orders\nFROM (\n  {inner}\n){g}{order}"
    g = f"\nGROUP BY {', '.join(dims)}" if dims else ""
    extra = "" if s.metric == "orders" else ", count(*) AS orders"
    value = METRICS[s.metric][1]
    if s.per_date:  # nights only exist from week 9, so count the weeks that are there
        value += " / (7.0 * count(DISTINCT week))"
    return f"SELECT {cols}{value} AS value{extra}\nFROM orders\nWHERE " + "\n  AND ".join(where) + g + order


# --- keyword rules -----------------------------------------------------------------------------
# Each rule removes the words it used. Any word left over that is not plain filler is reported, so nothing is ignored in silence.
# When a phrase could mean two things, it is reported too. A warning is cheaper than a confident wrong number.

LOSE, MAKE = r"los(?:e|es|ing|s|ses|t)", r"(?:mak(?:e|es|ing)|made|earn(?:s|ed|ing)?)"
METRIC_WORDS = [
    ("repeat_rate", r"repeat(?: rate| customers?)?|c[oa]me back|reorder\w*|retention|loyal\w*"),
    ("on_time", r"(?:delivered )?on[- ]?time(?: rate| deliver(?:y|ies))?|punctual\w*"),
    ("delivery_minutes", r"(?:average )?delivery (?:times?|minutes|speed)|minutes to deliver|how (?:fast|quick\w*)|how long(?= (?:does|do|did|is|are))|fastest|slowest|quickest"),
    ("net_gmv", r"net gmv(?: gmv minus refunds)?|net sales|gmv (?:minus|less|after|net of) refunds"),
    ("refund_rate", r"refund (?:rate|ratio|percent(?:age)?|%)(?: refunded gmv as (?:%|percent(?:age)?|a share) of gmv)?|refunded gmv as (?:%|percent(?:age)?|a share) of gmv"),
    ("refund_value", r"(?:value|amount|sum|total) of (?:the )?refunds?|total refunds?|refund(?:ed)? (?:gmv|value|amount|money)"),
    ("refund_count", r"(?:number|count) of (?:refunds|refunded orders|orders refunded)|refunds|refunded orders|refunded|refund"),
    ("margin_per_order", rf"making or losing(?: money)?|(?:contribution )?margins?(?: per order)?|profit\w*(?: per order)?|{LOSE}(?: (?:the )?(?:most|least|more|less))?(?: money)?|{MAKE}(?: (?:the )?(?:most|least|more|less))? money|unit economics"),
    ("discount_per_order", r"discounts?(?: per order)?"),
    ("aov", r"(?:average |avg |mean )?basket (?:sizes?|values?)|average order values?(?: gmv)?|basket(?: sizes?| values?)|(?:average|avg|mean) (?:gmv|order size|order|basket)(?: per order)?|gmv per order|aov|basket|order values?|ticket size"),
    ("gmv", r"gmv|sales"),
    ("orders", r"(?:how many |number of |count of )?(?:delivered )?(?:orders?|deliveries)(?: volume| count)?|volume|demand"),
]
UNIT = r"(?:city|cities|stores?|weeks?|hours?|hour bands?|promo(?: code)?s?|experiment groups?|groups?)"
ASK = r"(?:by|per|each|which|what|every|across|top|worst|best|compare|a|between)"
DIM_WORDS = [
    ("hour_band", rf"{ASK} (?:hour bands?|time bands?|bands?)"),
    ("hr", rf"{ASK} hours?|hourly|time of day|(?:what|which) time"),
    ("week", rf"{ASK} weeks?(?! \d)|weekly|week[- ](?:by|on|over)[- ]week|over time|trend\w*|over the weeks|grow(?:s|n|th|ing)?|shrinking|declin(?:e|ing)|chang(?:e|es|ed|ing)|(?:go|goes|gone|going|went) (?:up|down)"),
    ("experiment_group", rf"{ASK} (?:experiment |test )?groups?|experiment groups?|test groups?"),
    ("promo_code", r"(?:by|per|each|which|what|every|across|top|worst|best|compare|between) promo(?: code)?s?"),
    ("store_id", rf"(?:{ASK} )?(?:the )?(?:dark )?stores?"),
    ("city", rf"(?:{ASK} )?(?:the )?(?:city|cities)(?:[- ]wise)?"),
]
ALIAS = {"Bengaluru": r"bengaluru|bangalore|blr", "Mumbai": r"mumbai|bombay", "Gurugram": r"gurugram|gurgaon", "Hyderabad": r"hyderabad|hyd"}
PEOPLE = r"(?:customers?|users?|people|person|shoppers?|buyers?)"
# Words that carry no meaning for the query. A word that could change the answer must not be here.
STOP = set("""what whats is are was were the a an of in on at for to by per and or do does did we our us it its i me my show tell give gives gave given list see find
get gets got explain much many how which who whose with from during has have had been be than vs versus against compare compared comparison comparing difference
between their there that this these those they any order orders ordered ordering each every please most least highest lowest best worst top bottom biggest smallest
largest greatest fewest high low rank ranked ranking place placed placing made make makes making generate generates bring brings take takes come comes happen happens
across as so go came am pm money deliveries delivery rs rupees inr only just please zippto used generated total overall group""".split())
MAX_CHARS = 400
NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}
COUNT = r"(\d+|" + "|".join(NUM) + ")"
CLEAN = [  # rewrites that keep the meaning
    (r"\bhow many (?:rupees|rs|inr)", "how much money"), (r"\brefund(?:s|ed)? in (?:rupees|rs|inr)|\b(?:rupees|rs|inr) refunded", "refund value"),
    (r"\b(?:deliveries|delivery) (faster|slower|quicker)", r"delivery time \1"), (r"\b(?:faster|slower|quicker) (?:deliveries|delivery)", "delivery time"), (r"\bquicker", "faster"),
    (r"\bbut(?: also)?", "and"), (r"\bcash", "money"), (r"\b(?:burn|bleed)(?:s|ing|ed)?", "lose"), (r"\bnite", "night"), (r"\bwk", "week"),
    (r"'s\b", ""), (r"\blate[- ]night|\blate at night|\bnight[- ]?time", "night"), (r"\bday[- ]time|\bdaytime", "day"),
    (r"\bwith (?:and|or|vs|versus) without free delivery", "free delivery vs control"),
    (r"\b(?:the )?(?:most|least) (?:profitable|unprofitable) (hour|city|store|week)", r"which \1 margin"),
    (r"\b(?:lose|lost|losing) (?:\w+ )?(?:to|on|in) refunds", "refund value"), (r"\b(top|bottom) (?:\d+|three|five|ten) (stores|cities|weeks|hours)", r"\1 \2"),
    (r"\b(?:an?|the) (?:average|typical|single) (night |day )?order(?! values?| sizes?)", r"per \1order"),
    (r"\bpre(?:-launch)? (?:and|vs|versus|or) post[- ]launch", "before vs after launch"), (r"\b(?:after|since)( the)? launch (?:than|compared (?:to|with)) before(?: launch)?", "before vs after launch"),
    (r"\b(?:compared?|vs|versus|against|than) (?:with |to )?(?:the )?(?:last|previous|prior) week", "in weeks 15 and 16"),
    (r"(\bbetween \d{1,2} ?(?:am|pm)? and) midnight", r"\1 12 am"),
    (r"\bnet revenue after discounts.{0,200}?store-nights with no orders", ""), (r"\bdelivered within the promised minutes", ""), (r"\bafter cleaning", ""),
    (r"\bof customers with at least one(?: night)? order", ""), (r"\b(?:placed )?(?:2|two) or more", ""), (r"\b(?:can|could|would|will) you", ""),
    (r"\bi(?:'d| would) like to (?:see|know)", ""), (r"\bmost negative", ""), (r"\baverage(?= (?:contribution )?margin)", ""), (r"\b(?:busiest|quietest|peak) (nights?|days?|dates?)", r"single \1 orders"), (r"\b(?:busiest|quietest|peak|most popular) (\w+)", r"which \1 orders"),
    (r"\bdo (?:people|customers|users) (?=order)", ""), (r"\b(?:busiest|quietest)", "orders"),
    (r"(?:\brefund rate )?\brefunded gmv as (?:a )?(?:%|percent(?:age)?|share) of gmv", " refund rate")]
REFUSE = [  # (pattern, message, whether Claude may still try)
    (r"(?:how many|number of) (?:users|customers|people)(?: (?:are|were|was|is))?(?: there)? (?:in|on) (?:the |each |every |both )?(?:control|free|treatment|experiment|test|groups?)(?!.*\border)",
     "I only count customers who ordered, not everyone assigned to a group. See the Free delivery test page.", False),
    (r"duplicat\w*|utc|raw|timestamps?|spellings?|test orders?|cancel\w*", "That is about the raw files, and this page only has the cleaned orders. See Data quality or 12 answers.", False),
    (r"assigned|(?:up)?lift|significan\w*|p-?values?|confidence|statistic\w*", "That needs the experiment statistics. See the Free delivery test page.", False),
    (r"why|will|should|would|could|what if|next (?:day|week|month|quarter|year)|tomorrow|forecast\w*|predict\w*|expect\w*|cause[sd]?|because|reasons?",
     "I can report what the orders show, not why it happened or what comes next. See Forecast or Decision.", False),
    (r"revenue|turnover|income", "Revenue could mean two things here. Ask for GMV, the value of goods ordered, or for margin, what Zippto keeps after costs.", True),
    (r"not|no|non|never|exclud\w*|except|without|outside|besides|other than|apart from|\w+n't|minus", "I can't leave things out of a question. Ask for what you want included, such as \"orders in Bengaluru and Hyderabad\".", True),
]


def clean(q: str) -> str:
    q = unicodedata.normalize("NFKC", q[:MAX_CHARS])
    q = re.sub(r"\b(\d{1,2})[:.]00 ?(am|pm)\b", r"\1 \2", q.lower())
    q = re.sub(r"\b([01]?\d|2[0-3]):00\b", lambda m: f"{int(m[1]) % 12 or 12} {'pm' if int(m[1]) >= 12 else 'am'}", q)
    t = re.sub(r"[?!;:()\"“”]|\.(?!\d)", " ", q.lower().replace("’", "'")).replace(",", " , ")
    t = re.sub(r"\s+", " ", t).replace("discounts , minus", "discounts minus")
    for pat, new in CLEAN:
        t = re.sub(rf"{pat}(?![\w])", new, t)
    return " " + re.sub(r"\s+", " ", t).strip(" ,") + " "


HELLO = r"(?:(?:hi|hello|hey|namaste|good (?:morning|afternoon|evening)|help(?: me)?|thanks|thank you|ok|okay)(?: there)?|(?:what|how) (?:can|do|should) (?:you|i) (?:do|ask|answer|use this)|(?:who|what) are you|are you (?:an? )?(?:ai|bot|robot|human|chatgpt|llm)|how does this work)"
# Common words a visitor may misspell. Only a word the rules could not use is ever compared with these.
VOCAB = """orders margin refund refunds discount customers average delivery deliveries bengaluru bangalore mumbai gurugram gurgaon hyderabad night nights control
basket repeat weeks stores cities highest lowest profit""".split()


def spell(q, unknown):
    """(question with clear spelling mistakes put right, note that says so). The note is empty if nothing changed."""
    said, fixed = [], clean(q)
    for w in unknown:
        if len(w) < 4 or w == "stories" or not w.isascii() or not w.isalpha(): continue
        near = [v for v in VOCAB if v[0] == w[0] and abs(len(v) - len(w)) <= 1 and (sorted(v) == sorted(w) or difflib.SequenceMatcher(None, w, v).ratio() >= .84)]
        if near:
            best = max(near, key=lambda v: difflib.SequenceMatcher(None, w, v).ratio())
            fixed = re.sub(rf"\b{w}\b", best, fixed)
            said.append(f'"{w}" as "{best}"')
    return (fixed.strip(), f"I read {' and '.join(said)}.") if said else (q, "")


def parts(unknown):
    """The unused words as a short list."""
    short = [w if len(w) <= 60 else w[:30] + "…" for w in unknown]
    return ", ".join(short[:6]) + (f" and {len(short) - 6} more" if len(short) > 6 else "")


def refusal(q: str):
    """(message, whether Claude may still try) for questions the rules must not answer, else None."""
    if re.fullmatch(HELLO, re.sub(r"[^\w ]", "", q[:MAX_CHARS].lower()).strip()):
        return "I turn a question into a query on the cleaned orders. Try \"margin by city at night\", \"orders by week in Mumbai\" or \"refund rate by store\".", False
    t = re.sub(r"\bgmv minus refunds\b", " ", clean(q))
    return next(((msg, retry) for p, msg, retry in REFUSE if re.search(rf"(?<![\w-])(?:{p})(?![\w])", t)), None)


def hint(unknown):
    """What to say when no measure was found."""
    if {"rate", "rates"} & set(unknown):
        return "Which rate do you mean? I have the on-time rate, the refund rate and the repeat rate. For example, \"on-time rate by city, day and night\"."
    if any(not w.isascii() for w in unknown):
        return "I can only read questions in English."
    return f"I did not understand: {parts(unknown)}." if unknown else "I need a measure to look up."


def parse_rules(q: str):
    """Return (Spec or None, list of words that were not used)."""
    if refusal(q):
        return None, []
    full = left = clean(q)
    unknown, dims, spec = [], [], {}
    has = lambda pat, text=full: re.search(rf"(?<![\w-])(?:{pat})(?![\w])", text)

    def take(pat, first=False):
        """Remove the pattern from what is left and return its first match."""
        nonlocal left
        rx = rf"(?<![\w-])(?:{pat})(?![\w])"
        m = re.search(rx, left)
        if m:
            left = re.sub(r"\s+", " ", re.sub(rx, " ", left, count=1 if first else 0))
        return m

    # "by city and week" means by city, by week
    left = re.sub(rf"\b((?:by|per|each) {UNIT}) (?:and|,) (?:by )?(?={UNIT}\b(?! \d))", r"\1 by ", left)

    # Weeks. Launch is week 9 and the data ends in week 16. Only one period is read. A second one stays in `left` and is reported.
    lo, hi, n, w = 9, 16, r"(\d+)", r"(?:weeks? |wk )?"
    launch = r"(?:the )?(?:night )?launch"
    change = r"chang(?:e|es|ed|ing)|(?:go|goes|gone|going|went) (?:up|down)|grow(?:s|n|ing)?|grew|declin(?:e|es|ed|ing)|ris(?:e|es|en|ing)|rose|drop(?:s|ped)?|fall(?:s|en|ing)?|fell|(?:in|de)creas(?:e|es|ed|ing)|improv(?:e|es|ed|ing)"
    if has(change) and has(rf"(?:since|after|post)[- ]{launch}|{launch} change") and not has(r"nights?|free|control|weeks?|weekly|hours?|trend\w*|over time"):
        take(rf"{change}|(?:since|after|post)[- ]{launch}|{launch}")  # "did AOV change after launch" compares the two periods
        dims.append("since_launch"); lo = 1
    elif has(rf"(?:before|pre)[- ]{launch}") and has(rf"(?:since|after|post)[- ]{launch}|(?:before|pre)[- ]{launch} (?:and|vs|versus|or) (?:after|since)|(?:before and after|before vs after) {launch}") or has(rf"before (?:and|vs|versus|or) (?:after|since) {launch}"):
        take(rf"before (?:and|vs|versus|or) (?:after|since) {launch}|(?:before|pre|since|after|post)[- ]{launch}|after|since")
        dims.append("since_launch"); lo = 1
    elif m := (take(rf"between weeks? {n} (?:and|to) {w}{n}", True) or take(rf"(?:from )?weeks? {n} ?(?:to|-|–|through|until|till) ?{w}{n}", True)):
        lo, hi = sorted((int(m[1]), int(m[2])))
    elif m := take(rf"weeks? \d+(?: ?(?:,|and|vs|versus|or|against|with|compared to) ?(?:and )?{w}\d+(?! ?(?:am|pm)))+", True):
        spec["weeks"] = sorted({int(x) for x in re.findall(r"\d+", m[0])})
        lo, hi = spec["weeks"][0], spec["weeks"][-1]
        dims.append("week")
    elif m := take(rf"after weeks? {n}", True): lo = int(m[1]) + 1
    elif m := take(rf"(?:since|from) weeks? {n}(?: onwards?)?", True): lo = int(m[1])
    elif m := take(rf"(?:up to|until|till|through) weeks? {n}", True): lo, hi = 9 if has(launch) else 1, int(m[1])
    elif m := take(rf"before weeks? {n}", True): lo, hi = 9 if has(launch) else 1, int(m[1]) - 1
    elif m := take(rf"weeks? {n}", True): lo = hi = int(m[1])
    elif m := take(rf"(?:the )?(?:last|latest|final|past) (?:{COUNT} )?weeks?", True): lo = 17 - int(NUM.get(m[1], m[1] or 1))
    elif m := take(rf"(?:the )?first (?:{COUNT} )?weeks?|launch week", True):
        k = int(NUM.get(m[1], m[1] or 1))
        lo, hi = (9, 8 + k) if has("launch|night|free|control|test|experiment") else (1, k)
    elif take(rf"(?:before|pre)[- ]{launch}", True): lo, hi = 1, 8
    elif take(r"(?:over |across |in )?(?:all )?(?:the )?16 weeks|(?:the )?(?:whole|entire|full) period|all time"): lo, hi = 1, 16
    take(rf"(?:since|after|from|of|post)[- ]{launch}|during the (?:test|experiment)|so far")
    if not 1 <= lo <= hi <= 16 or any(not 1 <= x <= 16 for x in spec.get("weeks", [])):
        return None, ["those weeks (the data covers weeks 1 to 16)"]
    spec.update(week_from=lo, week_to=hi)

    # Hours
    h24 = lambda h, ap: int(h) % 12 + (12 if ap == "pm" else 0)
    hour, ends = r"(\d{1,2}) ?(am|pm)?", r"(\d{1,2}) ?(am|pm)"
    left = re.sub(r"\bmidnight(?= ?(?:to|and|-|until|till)\b)|(?<=to )midnight|(?<=until )midnight", "12 am", left)
    if m := (take(rf"between {hour} ?(?:and|to|-) ?{ends}", True) or take(rf"(?:from )?{hour} ?(?:to|-|–|until|till) ?{ends}", True)):
        if not (1 <= int(m[1]) <= 12 and 1 <= int(m[3]) <= 12):
            return None, [m[0].strip()]
        b = h24(m[3], m[4])
        # "11 to 2 pm" starts in the morning: without am or pm on the first hour, take the nearer start
        a = h24(m[1], m[2]) if m[2] else min((h24(m[1], x) for x in ("am", "pm")), key=lambda h: (b - h) % 24 or 24)
        spec["hours"] = [(a + i) % 24 for i in range((b - a) % 24 or 24)]
        if spec["hours"] == [0, 1, 2, 3]:
            spec.pop("hours"); spec["daypart"] = "night"
    elif take(r"after midnight"): spec["daypart"] = "night"
    elif m := take(r"(?:from|since|after|until|till|before|by) \d{1,2} ?(?:am|pm)", True):
        unknown.append(f"{m[0].strip()} (give a start and an end, such as 10 pm to 2 am)")
    elif m := take(r"(?:at )?\d{1,2} ?(?:am|pm)(?: ?(?:,|and|or|vs|versus) ?(?:at )?\d{1,2} ?(?:am|pm))*", True):
        hs = re.findall(r"(\d{1,2}) ?(am|pm)", m[0])
        if any(not 1 <= int(h) <= 12 for h, _ in hs):
            return None, [m[0].strip()]
        spec["hours"] = list(dict.fromkeys(h24(*h) for h in hs))
        if len(hs) > 1: dims.append("hr")
    elif take(r"(?:at )?midnight"): spec["hours"] = [0]

    # "night and day" is a split. "Per night" is a rate. Both are read before "night" and "day" become filters.
    side = lambda x: rf"{x}(?: orders?)?"
    link = r" (?:(?:and|or|,|vs|versus|than|against|compared (?:to|with)|for|of|on|in|at|during|the) )+"
    if take(rf"{side('night')}{link}{side('day')}(?! of)|{side('day')}{link}{side('night')}|daypart"): dims.append("daypart")
    if m := take(r"(?:per|a|each|every) (night|day)(?! (?:orders?|deliver(?:y|ies)|stores?|customers?|users?))"):
        spec["per_date"] = True
        if m[1] == "night": spec["daypart"] = "night"
    if take(r"(?:which|what|best|worst|by|in a single) (?:orders )?(?:day|night|date)s?(?! (?:orders?|stores?|customers?|users?|margin|aov|gmv|loss|refund|on|repeat|weeks?|promo|deliver\w*))"
            r"|single (?:day|night|date)s?|daily|nightly|(?:mon|tues|wednes|thurs|fri|satur|sun)days?|weekends?|weekdays?|yesterday|today|tonight"):
        unknown.append("single days (I can split by hour or week)")

    many = has(r"how many|number of|count of")
    for d, p in DIM_WORDS:
        named = d == "city" and any(has(a) for a in ALIAS.values())
        if d in ("city", "store_id") and take(rf"(?:in |across |over |for )?all (?:of )?(?:the )?(?:our )?(?:four |4 )?(?:{'cities' if d == 'city' else 'stores'})"):
            continue
        if take(p) and not named: dims.append(d)

    # Customers are the measure when they are counted, a filter word after a group name, and otherwise a part we cannot use
    metric = None
    SHARE = r"(?:share|percent(?:age)?|proportion|fraction|%)"
    noun = r"(?:order|delivery)(?! (?:time|minutes|speed))"
    per_order = has(rf"(?:per|each|an?|every) (?:(?:night|day|delivered|free|control|{'|'.join(ALIAS.values())}) ){{0,3}}{noun}")
    if take(rf"(?:per|a|each|every) {PEOPLE}"):
        metric = "orders_per_customer"
        if not take(METRIC_WORDS[-1][1]): unknown.append("per customer")
    elif has(rf"(?:how many|number of|count of|unique|active|distinct) (?:unique |active |distinct |different |night |day |free delivery |control )*{PEOPLE}"):
        take(rf"(?:how many|number of|count of|unique|active|distinct|different)|{PEOPLE}"); metric = "customers"
    elif m := take(rf"(?:by|which|what|top|best|worst|biggest) {PEOPLE}"):
        unknown.append(m[0].strip())
    else:
        left = re.sub(rf"\b(free(?: delivery)?|control|group|test) {PEOPLE}\b", r"\1", left)

    # The measure
    much = take(r"how much(?: money)?")
    share = take(rf"(?:what |the )*{SHARE}")
    biggest = has(rf"(?:biggest|largest|greatest|highest|smallest|lowest) (?:night |day )?(?:loss|profit)|{LOSE} (?:the )?(?:most|least|more|less)|{MAKE} (?:the )?(?:most|least|more|less) money")
    total = has(r"total|in total|altogether|sum|combined")
    text = left
    if much and metric is None and has(MAKE, left) and not any(has(p, left) for _, p in METRIC_WORDS[:-1]):
        take(MAKE); metric = "margin_per_order"  # "how much do we earn on a day order"
    for name, p in METRIC_WORDS:
        if metric: break
        if take(p): metric = name
    if metric is None and take(r"used"): metric = "orders"
    if metric is None and take(PEOPLE): metric = "customers"
    if metric in ("repeat_rate", "orders_per_customer"): take(PEOPLE)
    if metric == "customers": take(r"orders?|deliveries")
    elif has(PEOPLE, left): take(PEOPLE); unknown.append("customers")
    if (much or total or biggest or has(r"(?:per|each|a|every) week|weekly") and has(LOSE) or has(r"(?:profits?|loss(?:es)?)(?! margin| per)")) and not per_order:
        metric = {"margin_per_order": "total_margin", "discount_per_order": "total_discount", "refund_count": "refund_value"}.get(metric, metric)
    if metric == "refund_count" and has("rupees|rs|inr"): metric = "refund_value"
    if spec.get("per_date"):
        metric = {"margin_per_order": "total_margin", "discount_per_order": "total_discount", "aov": "gmv" if has("gmv") else "aov"}.get(metric, metric)
        if metric not in TOTALS and metric is not None: unknown.append("per night" if spec.get("daypart") == "night" else "per day")
        take(r"average|avg|mean|typical")
    if per_order:
        take(r"(?:per|each|an?|every) (?=(?:night |day )?orders?)")
        if metric == "gmv": metric = "aov"
        elif metric in TOTALS and metric != "orders": unknown.append("per order")
    if take(r"average|avg|mean|typical") and metric not in ("aov", "margin_per_order", "discount_per_order", "delivery_minutes", "on_time", "repeat_rate", "refund_rate", "orders_per_customer"):
        unknown.append("average")
    if total and metric in ("aov", "delivery_minutes"): unknown.append("total")
    if metric == "aov" and has(r"(?:average|avg|mean) (?:gmv|sales) (?:at night |by day )?(?:per|a|each|every) (?:night |day )?(?:week|store|city|hour)"):
        metric = "gmv"; unknown.append("average")
    if share and has(rf"{SHARE} (?:of )?(?:all |the |our )*(?:refunds|refund(?:ed)? (?:orders|gmv|value|amount|money)|(?:on[- ]time (?:orders|deliveries)|repeat customers) (?:are|were|come|came|happen))"):
        unknown.append("share")  # "what % of refunds are at night" is not the share of night orders refunded
    elif share and metric in ("refund_count", "refund_value"):
        metric = "refund_rate" if take("gmv|value|sales") else "refunded_share"
    if share and metric is None and has("night share"): metric = "orders"
    # A second measure
    for name, p in METRIC_WORDS[:-1]:
        if metric and take(p): unknown.append("two measures at once")
    if metric != "orders" and re.search(r"(?:\band|,|\bwith|\bplus|&|\bvs|\bversus) (?:the |total |number of |how many |night |day )*orders?\b", text) \
            or re.search(r"\borders? (?:and|,|plus|&|with) (?:the |an? |any |total |average |night |day )*(?:gmv|aov|sales|margin|profit|customers|refund|discount|repeat|on[- ]time)", full):
        unknown.append("two measures at once")
    if metric != "orders" and re.match(rf" (?:(?:show|give|me|the|total|night|day|how many|number of) )*orders? .*?(?:,|\band\b|\bwith\b|\bplus\b|&) .*?(?<![\w-])(?:{'|'.join(p for _, p in METRIC_WORDS[:-1])})(?!\w)", full):
        unknown.append("two measures at once")  # "orders in Mumbai and margin in Hyderabad"
    if metric != "orders" and has(r"and|with|plus") and has(r"(?:high|low|good|bad|many|few|most|least|more|less|fewer|highest|lowest|fewest) (?:night |day |total )*(?:orders|deliveries)(?! (?:refund|that|which|were|are))"):
        unknown.append("two measures at once")  # "high orders but low AOV"
    if metric in ("orders", "customers") and take(MAKE) and has(r"money"): unknown.append("money")
    if metric == "customers" and (m := re.search(r"\b(?:only|just|every (?:week|hour|city|store))\b", full)): unknown.append(m[0])
    if has(r"(?:vs|versus|against|than|compared (?:to|with)) (?:the |our )?(?:all|overall|total|average|city average)"): unknown.append("comparing with the total")

    # Filters
    cities = [c for c, p in ALIAS.items() if take(p)]
    night, day = take(r"nights?"), take(r"days?")
    if share and metric == "orders":
        of = rf"{SHARE} (?:of )?(?:(?!night)\w+ ){{0,3}}orders\b"
        is_night = r"(?:at |in |during |the )*night"
        if has(r"night share") or has(rf"{of}.*? (?:are|is|were|was|come|comes|came|happen|happens|placed)(?: placed| made)? {is_night}(?! (?:are|is|were|was|have|had|come|came|use|used|from))") or has(rf"{of}(?: (?:in|from) \w+)? (?:at|during)(?: the)? night(?! (?:are|is|were|was|have|had|come|came|use|used|from|in))"):
            metric, night = "night_share", None
            if day or spec.get("hours"): unknown.append("share")
        else: unknown.append("share")
    elif share and metric not in ("repeat_rate", "refund_rate", "refunded_share", "on_time"): unknown.append("share")
    free, ctrl = take(r"free(?:[- ]delivery)?(?: groups?)?|treatment(?: group)?|waive[dr]?"), take(r"control(?: groups?)?|paid (?:for )?delivery|paying for delivery")
    if take(r"experiment|test"): dims.append("experiment_group")
    if night and day: dims.append("daypart")
    elif night or day: spec["daypart"] = "night" if night else "day"
    if free and ctrl: dims.append("experiment_group")
    elif free or ctrl: spec["experiment_group"] = "free_delivery" if free else "control"
    if (free or ctrl or "experiment_group" in dims) and "daypart" not in dims and "daypart" not in spec and "hours" not in spec and metric != "night_share" and hi >= 9:
        spec["daypart"] = "night"  # delivery was only free at night
    if len(cities) > 1: dims.append("city")
    if m := take(r"better|worse|higher|lower|more|less|fewer|faster|slower|bigger|smaller|cheaper|greater"):
        # "Is on-time better at night?" needs the other side as well
        if not dims:
            if spec.get("experiment_group") and not cities: spec.pop("experiment_group"); dims.append("experiment_group")
            elif len(cities) == 1 and not (night or day): cities = []; dims.append("city")
            elif not cities and (night or day): spec.pop("daypart"); dims.append("daypart")
            else: unknown.append(m[0])
    if many and metric not in ("orders", "customers", "refund_count", "orders_per_customer", None): unknown.append("how many")
    take(r"how many|number of|count of")
    if m := has(r"(?:how many|number of|count of) (?:of )?(?:our |the |dark |night )*(stores|cities|promo codes|weeks|hours)"): unknown.append(f"how many {m[1]}")
    yes_no = re.match(r" (?:is|are|was|were|do|does|did|has|have) ", full)
    if not yes_no and not much and has(rf"orders? (?:that |which |are |were )*(?:{LOSE}|{MAKE}) money") or has(r"(?:which|what|loss[- ]making|unprofitable|profitable) (?:night |day )?orders(?! by| per)"):
        unknown.append("picking out single orders")

    # "Biggest", "worst" and "most" need something to rank. Without a split the answer would be a plain total or average.
    raw = " " + re.sub(r"[?,.!]|\bat (?:least|most)\b", " ", q.lower()) + " "
    best = has(r"biggest|largest|greatest|highest|smallest|lowest|fewest|fastest|slowest|quickest|best|worst|top|bottom|most|least|busiest|quietest|record|maximum|minimum|max|min", raw)
    if best and yes_no:  # "Is Mumbai the worst city?" needs the other cities too
        if len(cities) == 1 and dims in ([], ["city"]): cities, dims = [], ["city"]
        elif len(spec.get("hours", [])) == 1 and dims in ([], ["hr"]): spec.pop("hours"); dims = ["hr"]
        elif spec.get("experiment_group") and not dims: spec.pop("experiment_group"); dims = ["experiment_group"]
        elif spec.get("daypart") and not dims and not spec.get("per_date"): spec.pop("daypart"); dims = ["daypart"]
    if best and (spec.get("per_date") and not dims or has(r"in (?:a|one|any|a single) (?:night|day)", raw)): unknown.append("single days (I can split by hour or week)")
    elif best and (not dims or has(rf"(?:{best[0].strip()}) (?:night |day |single |gmv )*(?:order|basket)(?! (?:values?|sizes?|volumes?|counts?|numbers?))")): unknown.append(best[0].strip())

    unknown += [x for x in re.findall(r"[a-z]{2,}|\d+", left) if x not in STOP]
    unknown += [x for x in left.split() if any(c.isalpha() and not c.isascii() for c in x)]  # other scripts, such as Hindi
    if metric is None:
        return None, list(dict.fromkeys(unknown))
    dims = [d for d in dict.fromkeys(dims) if not (d == "daypart" and spec.get("daypart"))]
    if len(dims) > 2: unknown.append(f"split by {DIMS[dims[2]].lower()} (two splits at most)")
    return Spec(metric=metric, group_by=dims[:2], cities=cities, **spec), list(dict.fromkeys(unknown))


# --- Claude ------------------------------------------------------------------------------------

SYSTEM = """You turn a question about Zippto grocery orders into a query spec. You do not answer the question.
Night means 00:00 to 04:00 IST. Night delivery launched in week 9; data covers weeks 1 to 16. Default to weeks 9 to 16.
Use week_from and week_to for a run of weeks, and weeks only for separate weeks such as 9 and 16.
Set per_date for "per night" or "per day" with a total. Delivery was free only at night, so use night orders for questions about free delivery.
"Not Mumbai" means the other three cities. Leave a filter empty unless the question asks for it. Use group_by for comparisons, rankings and trends, at most two.
If the question needs anything the spec cannot express (causes, forecasts, experiment statistics, other data), set supported to false."""


class ClaudeReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    supported: bool
    spec: Optional[Spec]


def parse_claude(q: str, api_key: str, client=None):
    """Return a Spec, or None if Claude says the data cannot answer it. Raises on API failure."""
    if client is None:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key, timeout=30.0, max_retries=1)
    r = client.beta.messages.parse(
        model="claude-opus-5-6", max_tokens=4000, system=SYSTEM,
        output_config={"effort": "low"},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        messages=[{"role": "user", "content": q[:MAX_CHARS]}], output_format=ClaudeReply)
    if r.stop_reason != "end_turn" or r.parsed_output is None:
        raise RuntimeError(f"No usable reply ({r.stop_reason})")
    s = r.parsed_output.spec if r.parsed_output.supported else None
    if s and not (1 <= s.week_from <= s.week_to <= 16 and all(1 <= w <= 16 for w in s.weeks) and all(0 <= h <= 23 for h in s.hours)):
        return None
    return s


def describe(s: Spec) -> str:
    bits = [METRICS[s.metric][0] if "gmv" in s.metric else METRICS[s.metric][0].lower()]
    if s.per_date: bits.append("per night" if s.daypart == "night" else "per day")
    if s.group_by:
        bits.append("by " + " and ".join(DIMS[d].lower() for d in s.group_by))
    f = []
    if s.daypart: f.append(f"{s.daypart} orders")
    if s.cities: f.append(" and ".join(s.cities))
    if s.experiment_group: f.append("free delivery group" if s.experiment_group == "free_delivery" else "control group")
    if s.hours: f.append("at " + ", ".join(f"{h:02d}:00" for h in s.hours))
    if s.weeks: f.append("weeks " + " and ".join(str(w) for w in s.weeks))
    else: f.append(f"week {s.week_from}" if s.week_from == s.week_to else f"weeks {s.week_from} to {s.week_to}")
    return " ".join(bits) + ", " + ", ".join(f)
