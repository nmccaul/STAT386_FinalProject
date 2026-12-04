import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

CHATGPT = 2022.9
BLUE, RED, GRAY = "#2a6fb0", "#c0504d", "#888888"
CLAIMS = {
    "AI and junior jobs": (
        "ai_junior",
        "Of all HN comments that mention AI, the % that also mention juniors.",
        "Of posts that state a level, the % hiring interns, new grads or juniors.",
        "The entry-level share was already falling from 2015 to 2020, before AI tools. Talk took off after most of the drop.",
    ),
    "AI replacing developers": (
        "ai_replace_developers",
        "Of all HN comments that mention AI, the % that also mention replacing developers.",
        "Average number of job posts in each monthly Who is hiring? thread.",
        "Posts fell by about half in 2023 and stayed down, but that also lines up with the end of the 2021 hiring boom.",
    ),
    "Vibe coding": (
        "vibe_coding",
        "Of all HN comments that mention AI, the % that say \"vibe coding\".",
        "% of job posts that ask candidates to use AI tools.",
        "Posts asking for AI tool use went from about 1% in 2023 to 15% in 2026.",
    ),
    "AI engineers": (
        "ai_engineer",
        "Of all HN comments that mention AI, the % that say \"AI engineer\".",
        "% of job posts hiring an AI engineer.",
        "AI engineer went from under 1% of posts before 2023 to 7% in 2026.",
    ),
}


@st.cache_data
def load():
    posts = pd.read_csv("data/app/posts.csv.gz")
    talk = pd.read_csv("data/app/talk_counts.csv")
    talk["year"] = talk["month"].str[:4].astype(int)
    talk = talk.drop(columns="month").groupby("year").sum()
    return posts, talk


def chatgpt_rule(label=True):
    df = pd.DataFrame({"year": [CHATGPT], "text": ["ChatGPT"]})
    rule = alt.Chart(df).mark_rule(strokeDash=[4, 4], color=GRAY).encode(x="year:Q")
    if not label:
        return rule
    text = alt.Chart(df).mark_text(align="right", dx=-4, dy=8, color=GRAY, fontSize=11).encode(
        x="year:Q", y=alt.value(0), text="text:N")
    return rule + text


def line(df, y, title, color=BLUE, fmt=".1f"):
    base = alt.Chart(df).encode(
        x=alt.X("year:Q", axis=alt.Axis(format="d", tickMinStep=1), title=None),
        y=alt.Y(f"{y}:Q", title=title, scale=alt.Scale(zero=True)),
        tooltip=[alt.Tooltip("year:Q", format="d"), alt.Tooltip(f"{y}:Q", format=fmt, title=title)],
    )
    if "role" in df:
        base = base.encode(color=alt.Color("role:N", title=None), tooltip=[
            "role:N", alt.Tooltip("year:Q", format="d"), alt.Tooltip(f"{y}:Q", format=fmt, title=title)])
        chart = base.mark_line(point=True)
    else:
        chart = base.mark_line(point=alt.OverlayMarkDef(color=color), color=color)
    return (chart + chatgpt_rule()).properties(height=300)


def role_change(df, before=(2017, 2022), after=(2023, 2026)):
    # Each role's share after over its share before; 95% CI from the log ratio.
    period = np.where(df["year"].between(*before), "before", np.where(df["year"].between(*after), "after", None))
    counts = pd.crosstab(df["jev_role"], period)
    totals = counts.sum()
    ratio = (counts["after"] / totals["after"]) / (counts["before"] / totals["before"])
    se = np.sqrt(1 / counts["after"] - 1 / totals["after"] + 1 / counts["before"] - 1 / totals["before"])
    return pd.DataFrame({
        "role": counts.index, "ratio": ratio, "low": ratio * np.exp(-1.96 * se), "high": ratio * np.exp(1.96 * se),
    }).replace([np.inf, -np.inf], np.nan).dropna()


def posts_series(posts, claim):
    by_year = posts.groupby("year")
    if claim == "ai_junior":
        stated = posts[posts["jev_seniority"] != "unspecified"]
        entry = stated["jev_seniority"].isin(["intern", "new grad", "junior"])
        return entry.groupby(stated["year"]).mean() * 100
    if claim == "ai_replace_developers":
        return by_year.size() / by_year["month"].nunique()
    if claim == "vibe_coding":
        return (posts["jev_ai_type"] == "uses AI").groupby(posts["year"]).mean() * 100
    return (posts["jev_role"] == "AI engineer").groupby(posts["year"]).mean() * 100


st.set_page_config(page_title="AI and Tech Hiring", layout="wide")
posts, talk = load()

st.title("What AI is doing to tech jobs")
st.caption("Hacker News \"Who is hiring?\" posts labeled by Jev, and Hacker News comment counts from Algolia. 2026 is a partial year.")

with st.sidebar:
    years = st.slider("Years", 2011, 2026, (2015, 2026))
    roles = st.multiselect("Roles", sorted(posts["jev_role"].unique()), default=["AI engineer", "ML engineer", "data scientist", "frontend", "mobile"])
    levels = st.multiselect("Levels", sorted(posts["jev_seniority"].unique()))
    ai_types = st.multiselect("AI type", sorted(posts["jev_ai_type"].unique()))

base = posts
if levels:
    base = base[base["jev_seniority"].isin(levels)]
if ai_types:
    base = base[base["jev_ai_type"].isin(ai_types)]
filtered = base[base["year"].between(*years)]
posts = posts[posts["year"].between(*years)]
talk = talk.loc[years[0]:years[1]]

roles_tab, claims_tab, salary_tab = st.tabs(["Roles", "Claims vs posts", "Salary"])

with roles_tab:
    st.subheader("Change in each role's share of posts, 2023–26 vs 2017–22")
    change = role_change(base)
    change["highlight"] = change["role"].isin(roles)
    order = change.sort_values("ratio")["role"].tolist()
    x = alt.X("ratio:Q", scale=alt.Scale(type="log"), title="Share ratio (1× = moved with the market)",
              axis=alt.Axis(values=[0.25, 0.5, 1, 2, 4, 8, 16], format="~g"))
    y = alt.Y("role:N", sort=order, title=None)
    bars = alt.Chart(change).mark_rule(strokeWidth=2).encode(x="low:Q", x2="high:Q", y=y,
        color=alt.condition("datum.highlight", alt.value("#5aa9e6"), alt.value("#777777")))
    dots = alt.Chart(change).mark_circle(size=80).encode(
        x=x, y=y, color=alt.condition("datum.highlight", alt.value("#5aa9e6"), alt.value("#777777")),
        tooltip=["role:N", alt.Tooltip("ratio:Q", format=".2f"), alt.Tooltip("low:Q", format=".2f"), alt.Tooltip("high:Q", format=".2f")])
    one = alt.Chart(pd.DataFrame({"ratio": [1]})).mark_rule(color=GRAY).encode(x="ratio:Q")
    st.altair_chart((bars + dots + one).properties(height=420), width="stretch")

    st.subheader("Share of posts by year")
    shares = pd.crosstab(filtered["year"], filtered["jev_role"], normalize="index") * 100
    shares = shares[[r for r in roles if r in shares]].reset_index().melt("year", var_name="role", value_name="share")
    st.altair_chart(line(shares, "share", "Share of posts (%)"), width="stretch")
    st.caption(f"{len(filtered):,} posts")

with claims_tab:
    name = st.radio("Claim", list(CLAIMS), horizontal=True)
    col, talk_desc, posts_desc, takeaway = CLAIMS[name]
    st.markdown(f"**{takeaway}**")
    talk_share = (talk[col] / talk["ai"] * 100).rename("talk").reset_index()
    series = posts_series(posts, col).rename("posts").reset_index()
    left, right = st.columns(2)
    with left:
        st.markdown("##### What Hacker News says")
        st.caption(talk_desc)
        st.altair_chart(line(talk_share, "talk", "% of AI comments", color=RED, fmt=".2f"), width="stretch")
    with right:
        st.markdown("##### What job posts show")
        st.caption(posts_desc)
        chart = line(series, "posts", "Posts per month" if col == "ai_replace_developers" else "% of posts")
        if col == "ai_junior" and years[0] <= 2020 <= years[1]:
            band = alt.Chart(pd.DataFrame({"start": [2019.5], "end": [2020.5]})).mark_rect(color="#dddddd", opacity=0.5).encode(x="start:Q", x2="end:Q")
            chart = band + chart
        st.altair_chart(chart, width="stretch")

with salary_tab:
    paid = filtered[filtered["salary_usd"].notna()]
    if roles:
        paid = paid[paid["jev_role"].isin(roles)]
    st.caption(f"{len(paid):,} posts list a USD salary. Each is the midpoint of the posted range.")

    by_year = paid.groupby("year")["salary_usd"].agg(
        median="median", q1=lambda s: s.quantile(0.25), q3=lambda s: s.quantile(0.75), n="size").reset_index()
    by_year = by_year[by_year["n"] >= 20]
    money = alt.Axis(format="$,.0f")
    band = alt.Chart(by_year).mark_area(opacity=0.25, color=BLUE).encode(
        x=alt.X("year:Q", axis=alt.Axis(format="d", tickMinStep=1), title=None),
        y=alt.Y("q1:Q", title="Salary (USD)", axis=money), y2="q3:Q")
    med = alt.Chart(by_year).mark_line(point=True, color=BLUE).encode(
        x="year:Q", y="median:Q",
        tooltip=[alt.Tooltip("year:Q", format="d"), alt.Tooltip("median:Q", format="$,.0f"),
                 alt.Tooltip("q1:Q", format="$,.0f", title="25th pct"), alt.Tooltip("q3:Q", format="$,.0f", title="75th pct"), "n:Q"])
    st.markdown("##### Median salary by year (band is the middle 50%)")
    st.altair_chart((band + med + chatgpt_rule()).properties(height=300), width="stretch")
    st.caption("Years with fewer than 20 salaries are left out.")

    counts = paid["jev_ai_type"].value_counts()
    paid = paid.assign(ai_type=paid["jev_ai_type"] + " (n=" + paid["jev_ai_type"].map(counts).astype(str) + ")")
    st.markdown("##### Salary by AI type")
    box = alt.Chart(paid).mark_boxplot(color=BLUE).encode(
        x=alt.X("ai_type:N", title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("salary_usd:Q", title="Salary (USD)", axis=money, scale=alt.Scale(domain=[0, 400_000], clamp=True)),
    ).properties(height=320)
    st.altair_chart(box, width="stretch")
