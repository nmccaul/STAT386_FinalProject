import altair as alt
import pandas as pd
import streamlit as st

CHATGPT = 2022.9
CLAIMS = {
    "AI and junior jobs": ("ai_junior", "Entry-level share of posts that state a level (%)"),
    "AI replacing developers": ("ai_replace_developers", "Job posts per month"),
    "Vibe coding": ("vibe_coding", "Posts asking for AI tool use (%)"),
    "AI engineers": ("ai_engineer", "AI engineer share of posts (%)"),
}


@st.cache_data
def load():
    posts = pd.read_csv("data/app/posts.csv.gz")
    talk = pd.read_csv("data/app/talk_counts.csv")
    talk["year"] = talk["month"].str[:4].astype(int)
    talk = talk.drop(columns="month").groupby("year").sum()
    return posts, talk


def line(df, y, title):
    chart = alt.Chart(df).mark_line(point=True).encode(
        x=alt.X("year:Q", axis=alt.Axis(format="d"), title=None),
        y=alt.Y(f"{y}:Q", title=title),
    )
    if "role" in df:
        chart = chart.encode(color=alt.Color("role:N", title=None))
    rule = alt.Chart(pd.DataFrame({"year": [CHATGPT]})).mark_rule(strokeDash=[4, 4], color="gray").encode(x="year:Q")
    return (chart + rule).properties(height=280)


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

posts = posts[posts["year"].between(*years)]
talk = talk.loc[years[0]:years[1]]
filtered = posts
if levels:
    filtered = filtered[filtered["jev_seniority"].isin(levels)]
if ai_types:
    filtered = filtered[filtered["jev_ai_type"].isin(ai_types)]

roles_tab, claims_tab, salary_tab, posts_tab = st.tabs(["Roles", "Claims vs posts", "Salary", "Posts"])

with roles_tab:
    shares = pd.crosstab(filtered["year"], filtered["jev_role"], normalize="index") * 100
    shares = shares[[r for r in roles if r in shares]].reset_index().melt("year", var_name="role", value_name="share")
    st.altair_chart(line(shares, "share", "Share of posts (%)"), width="stretch")
    st.caption(f"{len(filtered):,} posts")

with claims_tab:
    name = st.radio("Claim", list(CLAIMS), horizontal=True)
    col, posts_label = CLAIMS[name]
    talk_share = (talk[col] / talk["ai"] * 100).rename("talk").reset_index()
    left, right = st.columns(2)
    left.altair_chart(line(talk_share, "talk", "Share of HN comments that say \"AI\" (%)"), width="stretch")
    series = posts_series(posts, col).rename("posts").reset_index()
    right.altair_chart(line(series, "posts", posts_label), width="stretch")

with salary_tab:
    paid = filtered[filtered["jev_role"].isin(roles) & filtered["salary_usd"].notna()] if roles else filtered[filtered["salary_usd"].notna()]
    st.caption(f"{len(paid):,} posts list a USD salary. Each is the midpoint of the posted range.")
    for x, title in [("year:O", "Year"), ("jev_ai_type:N", "AI type")]:
        box = alt.Chart(paid).mark_boxplot().encode(
            x=alt.X(x, title=title, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("salary_usd:Q", title="Salary (USD)", axis=alt.Axis(format="$,.0f"),
                    scale=alt.Scale(domain=[0, 400_000], clamp=True)),
        ).properties(height=320)
        st.altair_chart(box, width="stretch")

with posts_tab:
    shown = filtered[filtered["jev_role"].isin(roles)] if roles else filtered
    st.dataframe(
        shown[["month", "header", "jev_role", "jev_seniority", "jev_ai_type", "salary_usd"]].sort_values("month", ascending=False),
        hide_index=True, width="stretch",
    )
