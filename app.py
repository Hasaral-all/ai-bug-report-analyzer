import csv
import io
import json
import re
from datetime import date
from pathlib import Path

import altair as alt
import pandas as pd

import streamlit as st

from analyzer import analyze_bug

COLORS = {"Low": "#22C55E", "Medium": "#FBBF24", "High": "#FB8C1E", "Critical": "#EF4452"}
DOTS = {"Low": "🟢", "Medium": "🟡", "High": "🟠", "Critical": "🔴"}
TYPES = ["Positive", "Negative", "Boundary"]
EXAMPLES = [
    ("Upload crash", ":material/cloud_upload:", "App crashes when uploading a large image"),
    ("Login failure", ":material/person_off:", "Login button does not work"),
    ("Typo", ":material/title:", "Spelling mistake on the home page title"),
]

def parse_case(case):
    kind = next((t for t in TYPES if case.startswith(t)), "Test")
    body = case.split(":", 1)[1].strip() if kind != "Test" and ":" in case else case
    parts = re.split(r"Expected(?: result)?:", body, maxsplit=1, flags=re.IGNORECASE)
    steps = re.split(r"(?:^|(?<=\.\s))(?:Step\s*)?\d+[.:]\s+", parts[0].strip())
    expected = parts[1].strip() if len(parts) == 2 else ""
    return kind, [s.strip() for s in steps if s.strip()], expected


def to_csv(result):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["No", "Type", "Steps", "Expected result", "Category", "Severity"])
    for number, case in enumerate(result["test_cases"], start=1):
        kind, steps, expected = parse_case(case)
        writer.writerow([number, kind, " | ".join(steps), expected,
                         result["category"], result["severity"]])
    return out.getvalue().encode("utf-8-sig")


def to_report(text, result):
    cases = "\n".join(f"{n}. {c}" for n, c in enumerate(result["test_cases"], start=1))
    return (f"# Bug analysis\n\n{text}\n\n- Category: {result['category']}\n"
            f"- Severity: {result['severity']}\n\n## Test cases\n\n{cases}\n")


DB = Path(__file__).with_name("history.json")
LEVELS = list(COLORS)
BADGE = {"Low": "green", "Medium": "yellow", "High": "orange", "Critical": "red"}
ART = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 150">
<rect x="45" y="22" width="150" height="96" rx="10" fill="#2E2385"/><rect x="25" y="120" width="190" height="10" rx="5" fill="#7E5BFA"/>
<ellipse cx="105" cy="72" rx="22" ry="28" fill="#EF4452"/><circle cx="105" cy="40" r="11" fill="#fff"/>
<path d="M105 46v52M82 58l-16-9M82 76H64M84 90l-15 12M128 58l16-9M128 76h18M126 90l15 12" stroke="#fff" stroke-width="3"/>
<circle cx="163" cy="66" r="23" fill="none" stroke="#FBBF24" stroke-width="7"/><path d="M179 83l20 22" stroke="#FBBF24" stroke-width="9" stroke-linecap="round"/></svg>"""


def load_history():
    try:
        return json.loads(DB.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def save_history():
    DB.write_text(json.dumps(st.session_state.history, indent=1), encoding="utf-8")


def go(page, item=None):
    st.session_state.page = page
    if item:
        st.session_state.current = item


def use_example(text):
    st.session_state.bug = text


def clear_form():
    st.session_state.bug = ""
    st.session_state.pop("current", None)


def clear_history():
    st.session_state.history = []
    st.session_state.pop("current", None)
    save_history()


def clear_filters():
    st.session_state.search = ""
    st.session_state.levels = []


def header(title, text):
    with st.container(border=True):
        words, art = st.columns([3, 1], vertical_alignment="center")
        words.title(title)
        words.write(text)
        art.image(ART, width=180)


STATUSES = ["New", "In progress", "Resolved", "Closed"]
STATUS_COLORS = ["#4F8CF7", "#A855F7", "#22C55E", "#8A91A8"]
CSS = """<style>.block-container {max-width: 1250px; padding-top: 3rem;}
h3 {font-size: 1.05rem !important;} [data-testid="stMetricValue"] {font-weight: 700;}</style>"""


def set_status(item, key):
    item["status"] = st.session_state[key]
    save_history()


def status_box(item, key):
    st.selectbox("Status", STATUSES, index=STATUSES.index(item.get("status", "New")),
                 key=key, on_change=set_status, args=(item, key))


def projects():
    return sorted({h.get("project", "General") for h in st.session_state.history} | {"General"})


def stats(items):
    scores = [h["result"]["quality_score"] for h in items if "quality_score" in h["result"]]
    runs = [v for h in items for v in h.get("runs", {}).values() if v in ("Pass", "Fail")]
    return (len(items), round(sum(scores) / len(scores), 1) if scores else None,
            sum(h.get("status", "New") in STATUSES[:2] for h in items),
            round(100 * runs.count("Pass") / len(runs)) if runs else None)


def donut(data, field, domain, colors):
    color = alt.Color(f"{field}:N", scale=alt.Scale(domain=domain, range=colors),
                      legend=alt.Legend(orient="bottom", title=None, columns=2))
    base = alt.Chart(data)
    ring = base.mark_arc(innerRadius=58, outerRadius=80).encode(
        theta="count():Q", color=color, tooltip=[field, "count()"])
    total = base.mark_text(size=28, fontWeight="bold", color="#8A91A8").encode(text="count():Q")
    st.altair_chart((ring + total).properties(height=250))


def dashboard():
    title, project_col, range_col = st.columns([3, 1, 2], vertical_alignment="bottom")
    title.title("Bug Dashboard")
    project = project_col.selectbox("Project", ["All projects"] + projects())
    days = range_col.segmented_control("Range", [7, 14, 30, 90], default=30,
                                       format_func=lambda d: f"{d}d") or 30
    items = [h for h in st.session_state.history
             if project in ("All projects", h.get("project", "General"))]
    age = lambda h: (date.today() - date.fromisoformat(h["date"])).days
    now = [h for h in items if age(h) < days]
    before = [h for h in items if days <= age(h) < 2 * days]
    labels = ["Total reports", "Avg quality score", "Open bugs", "Test pass rate"]
    for i, (column, label, value, old) in enumerate(zip(st.columns(4), labels, stats(now), stats(before))):
        delta = None if value is None or old is None or not before else round(value - old, 1)
        shown = "–" if value is None else f"{value}%" if i == 3 else value
        column.metric(label, shown, delta, delta_color="inverse" if i == 2 else "normal", border=True)
    if not now:
        st.info("No bugs in this range.")
        st.button("Analyze a bug", type="primary", on_click=go, args=("Analyze",))
        return
    data = pd.DataFrame([{"Date": h["date"][5:], "Severity": h["result"]["severity"],
                          "Type": h["result"]["category"], "Status": h.get("status", "New"),
                          "Quality": h["result"].get("quality_score")} for h in now])
    severity = alt.Color("Severity:N", scale=alt.Scale(domain=LEVELS, range=list(COLORS.values())),
                         legend=alt.Legend(orient="bottom", title=None))
    day = alt.X("Date:O", title=None, axis=alt.Axis(labelAngle=0))
    left, right = st.columns([3, 2])
    with left.container(border=True):
        st.subheader("Bug reports over time")
        st.altair_chart(alt.Chart(data).mark_bar(size=28).encode(
            x=day, y=alt.Y("count():Q", title=None), color=severity,
            tooltip=["Date", "Severity", "count()"]).properties(height=260))
    with right.container(border=True):
        st.subheader("Quality score trend")
        st.altair_chart(alt.Chart(data.dropna()).mark_line(point=True, color="#7E5BFA").encode(
            x=day, y=alt.Y("mean(Quality):Q", title=None, scale=alt.Scale(domain=[0, 10]))
        ).properties(height=260))
    one, two, three = st.columns(3)
    with one.container(border=True):
        st.subheader("By severity")
        donut(data, "Severity", LEVELS, list(COLORS.values()))
    with two.container(border=True):
        st.subheader("By type")
        base = alt.Chart(data).encode(y=alt.Y("Type:N", sort="-x", title=None),
                                      x=alt.X("count():Q", axis=None))
        st.altair_chart((base.mark_bar(color="#7E5BFA", cornerRadius=4) + base.mark_text(
            align="left", dx=5, color="#8A91A8").encode(text="count():Q")).properties(height=250))
    with three.container(border=True):
        st.subheader("By status")
        donut(data, "Status", STATUSES, STATUS_COLORS)
    with st.container(border=True):
        st.subheader("Latest bugs")
        st.dataframe([{"Date": h["date"], "Bug": h["text"], "Severity": h["result"]["severity"],
                       "Status": h.get("status", "New")} for h in now[:8]], hide_index=True)


def set_run(item, n, key):
    item.setdefault("runs", {})[str(n)] = st.session_state[key]
    save_history()


def cases_page():
    header("Test Cases", "Run each test and mark it. The dashboard shows the pass rate.")
    history = st.session_state.history
    if not history:
        st.info("Analyze a bug first.")
        return
    i = st.selectbox("Bug", range(len(history)), format_func=lambda i: history[i]["text"][:80])
    item = history[i]
    for n, case in enumerate(item["result"]["test_cases"]):
        kind, steps, expected = parse_case(case)
        with st.container(border=True):
            st.subheader(f"{n + 1}. {kind}")
            st.markdown("\n".join(f"{k}. {v}" for k, v in enumerate(steps, 1)))
            if expected:
                st.write(f"**Expected:** {expected}")
            key = f"run{len(history) - i}_{n}"
            st.radio("Result", ["Not run", "Pass", "Fail"], horizontal=True, key=key,
                     index=["Not run", "Pass", "Fail"].index(item.get("runs", {}).get(str(n), "Not run")),
                     on_change=set_run, args=(item, n, key))


def analyze():
    header("Analyze a Bug", "Paste a bug report to get severity, type and test cases.")
    for column, (label, icon, text) in zip(st.columns(3), EXAMPLES):
        column.button(label, icon=icon, on_click=use_example, args=(text,), width="stretch")
    bug = st.text_area("Bug report", key="bug", height=120,
                       placeholder="What happened, where, and what you expected...")
    project = st.selectbox("Project", projects(), accept_new_options=True, key="project")
    run, clear = st.columns([4, 1])
    clear.button("Clear", icon=":material/close:", on_click=clear_form, width="stretch")
    if run.button("Analyze bug", icon=":material/rocket_launch:", type="primary", width="stretch"):
        if not bug.strip():
            st.warning("Enter a bug report first.")
        else:
            try:
                with st.spinner("Analyzing..."):
                    result = analyze_bug(bug.strip())
            except Exception as error:
                print(f"Analysis error: {error}")
                st.error("Analysis failed. Check your connection and try again.")
            else:
                item = {"date": date.today().isoformat(), "text": bug.strip(), "result": result,
                        "project": project or "General", "status": "New"}
                st.session_state.history.insert(0, item)
                st.session_state.current = item
                save_history()
    if "current" not in st.session_state:
        return
    item = st.session_state.current
    result = item["result"]
    with st.container(border=True):
        st.subheader(f"{result['category']} bug")
        st.badge(f"{result['severity']} severity", color=BADGE[result["severity"]])
        st.write(item["text"])
        if "quality_score" in result:
            st.progress(min(result["quality_score"], 10) / 10,
                        f"Report quality: {result['quality_score']}/10")
        status_box(item, "current_status" + item["text"])
    cases = [parse_case(c) for c in result["test_cases"]]
    for n, (tab, (_, steps, expected)) in enumerate(zip(st.tabs([c[0] for c in cases]), cases)):
        with tab:
            st.markdown("\n".join(f"{i}. {step}" for i, step in enumerate(steps, 1)))
            if expected:
                st.success(f"**Expected result:** {expected}")
    left, right = st.columns(2)
    left.download_button("Download CSV", to_csv(result), "test_cases.csv", "text/csv",
                         icon=":material/table:", width="stretch")
    right.download_button("Download report", to_report(item["text"], result), "bug_report.md",
                          "text/markdown", icon=":material/description:", width="stretch")


def history_page():
    header("Bug Reports", "Search, filter and reopen analyzed bugs.")
    a, b, c = st.columns([3, 3, 1], vertical_alignment="bottom")
    search = a.text_input("Search", key="search")
    levels = b.multiselect("Severity", LEVELS, key="levels")
    c.button("Clear", on_click=clear_filters, width="stretch")
    for n, item in enumerate(st.session_state.history):
        result = item["result"]
        if search.lower() not in item["text"].lower() or (levels and result["severity"] not in levels):
            continue
        with st.container(border=True):
            info, action = st.columns([5, 1], vertical_alignment="center")
            info.badge(result["severity"], color=BADGE[result["severity"]])
            info.write(item["text"])
            info.caption(f"{item['date']} · {result['category']}")
            with action:
                status_box(item, f"status{n}_{item['text']}")
            action.button("Open", key=f"open{n}", on_click=go, args=("Analyze", item), width="stretch")
    with st.popover("Clear all history", icon=":material/delete:"):
        st.write("This deletes every saved bug.")
        st.button("Yes, delete all", on_click=clear_history, type="primary")


st.set_page_config(page_title="BugAnalyzer AI", page_icon="🐞", layout="wide")
if "history" not in st.session_state:
    st.session_state.history = load_history()
# keep typed text when the user switches pages
for key in ("bug", "search", "levels"):
    if key in st.session_state:
        st.session_state[key] = st.session_state[key]
PAGES = {"Dashboard": dashboard, "Analyze": analyze, "Bug Reports": history_page,
         "Test Cases": cases_page}
ICONS = {"Dashboard": "📊", "Analyze": "🔍", "Bug Reports": "🐞", "Test Cases": "✅"}
st.markdown(CSS, unsafe_allow_html=True)
with st.sidebar:
    st.title("🐞 BugAnalyzer")
    st.caption("Analyze • Understand • Fix")
    page = st.radio("Menu", list(PAGES), key="page", format_func=lambda p: f"{ICONS[p]}  {p}")
    st.divider()
    st.caption("Recent bugs")
    for n, item in enumerate(st.session_state.history[:4]):
        st.button(item["text"][:26], key=f"recent{n}", on_click=go, args=("Analyze", item), width="stretch")
    st.caption("Theme: ⋮ → Settings → Theme")
PAGES[page]()
