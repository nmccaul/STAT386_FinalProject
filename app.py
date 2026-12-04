import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

CHATGPT = 2022.9

# Each claim: what we search for in HN comments, how we measure it in posts, and what we found.
CLAIMS = [
    {
        "title": "AI is killing junior jobs",
        "talk": "ai_junior",
        "posts_label": "Entry-level share of posts (%)",
        "story": "People started talking about AI and junior jobs a lot more after 2023. "
                 "But the share of entry-level posts was already falling before AI coding tools existed, "
                 "and it hasn't dropped much since.",
    },
    {
        "title": "AI is replacing developers",
        "talk": "ai_replace_developers",
        "posts_label": "Job posts per month",
        "story": "Talk about AI replacing developers went up after ChatGPT, and job posts did fall around the same time. "
                 "But posts started falling in 2022 when the hiring boom ended, so AI isn't the only explanation.",
    },
    {
        "title": "Everyone is vibe coding now",
        "talk": "vibe_coding",
        "posts_label": "Posts asking for AI tools (%)",
        "story": "Vibe coding talk only shows up in 2025. Posts asking people to use AI tools were already growing "
                 "and are still climbing, so this one holds up.",
    },
    {
        "title": "AI engineer is the new hot job",
        "talk": "ai_engineer",
        "posts_label": "AI engineer share of posts (%)",
        "story": "AI engineer went from almost no posts to one of the bigger roles in a few years. "
                 "Talk about AI engineers on HN grew much less than the posts did.",
    },
]


@st.cache_data
def load():
    posts = pd.read_csv("data/app/posts.csv.gz")
    talk = pd.read_csv("data/app/talk_counts.csv")
    talk["year"] = talk["month"].str[:4].astype(int)
    talk = talk.drop(columns="month").groupby("year").sum()
    return posts, talk


def line_chart(df, y, y_title, color="#4c9be8"):
    line = alt.Chart(df).mark_line(point=alt.OverlayMarkDef(color=color), color=color).encode(
        x=alt.X("year:Q", title=None, axis=alt.Axis(format="d")),
        y=alt.Y(y, title=y_title),
        tooltip=["year", alt.Tooltip(y, format=".2f")],
    )
    chatgpt = alt.Chart(pd.DataFrame({"year": [CHATGPT]})).mark_rule(strokeDash=[4, 4], color="gray").encode(x="year:Q")
    return (line + chatgpt).properties(height=250)


def posts_measure(posts, talk_col):
    if talk_col == "ai_junior":
        stated = posts[posts["jev_seniority"] != "unspecified"]
        is_entry = stated["jev_seniority"].isin(["intern", "new grad", "junior"])
        return is_entry.groupby(stated["year"]).mean() * 100
    if talk_col == "ai_replace_developers":
        return posts.groupby("year").size() / posts.groupby("year")["month"].nunique()
    if talk_col == "vibe_coding":
        return (posts["jev_ai_type"] == "uses AI").groupby(posts["year"]).mean() * 100
    return (posts["jev_role"] == "AI engineer").groupby(posts["year"]).mean() * 100


def role_change(posts):
    # Each role's share of posts in 2023-26 divided by its share in 2017-22.
    before = posts[posts["year"].between(2017, 2022)]["jev_role"].value_counts()
    after = posts[posts["year"].between(2023, 2026)]["jev_role"].value_counts()
    ratio = (after / after.sum()) / (before / before.sum())
    # 95% confidence interval, done on the log scale.
    se = np.sqrt(1 / after - 1 / after.sum() + 1 / before - 1 / before.sum())
    return pd.DataFrame({
        "role": ratio.index,
        "ratio": ratio,
        "low": ratio * np.exp(-1.96 * se),
        "high": ratio * np.exp(1.96 * se),
    }).dropna()


st.set_page_config(page_title="AI and Tech Hiring", layout="wide")
posts, talk = load()

with st.sidebar:
    years = st.slider("Years", 2011, 2026, (2015, 2026))
    roles = st.multiselect(
        "Roles", sorted(posts["jev_role"].unique()),
        default=["AI engineer", "ML engineer", "data scientist", "frontend", "mobile"],
    )
    levels = st.multiselect("Levels", sorted(posts["jev_seniority"].unique()))

all_years = posts
posts = posts[posts["year"].between(*years)]
talk = talk.loc[years[0]:years[1]]
if levels:
    posts = posts[posts["jev_seniority"].isin(levels)]
    all_years = all_years[all_years["jev_seniority"].isin(levels)]

st.title("What AI is doing to tech jobs")
st.write(
    "We compared what people on Hacker News say AI is doing to tech jobs with what the monthly "
    "\"Who is hiring?\" job posts actually show. The dashed line in each chart is when ChatGPT came out."
)

st.header("Which jobs grew and which shrank")
st.write(
    "Each dot is a role's share of posts after ChatGPT compared to before. Anything right of the gray line "
    "grew faster than the job market, and anything left of it shrank. AI engineer grew the most by far."
)
change = role_change(all_years)
order = change.sort_values("ratio")["role"].tolist()
x = alt.X("ratio:Q", scale=alt.Scale(type="log"), title="Change in share of posts (1 = same as the market)")
y = alt.Y("role:N", sort=order, title=None)
error_bars = alt.Chart(change).mark_rule(color="#4c9be8").encode(x="low:Q", x2="high:Q", y=y)
dots = alt.Chart(change).mark_circle(size=80, color="#4c9be8").encode(x=x, y=y, tooltip=["role", alt.Tooltip("ratio", format=".2f")])
one = alt.Chart(pd.DataFrame({"ratio": [1]})).mark_rule(color="gray").encode(x="ratio:Q")
st.altair_chart((error_bars + dots + one).properties(height=400), width="stretch")

st.write("Here's how the roles picked in the sidebar changed year by year.")
shares = pd.crosstab(posts["year"], posts["jev_role"], normalize="index") * 100
shares = shares[[r for r in roles if r in shares.columns]]
shares = shares.reset_index().melt("year", var_name="role", value_name="share")
role_lines = alt.Chart(shares).mark_line(point=True).encode(
    x=alt.X("year:Q", title=None, axis=alt.Axis(format="d")),
    y=alt.Y("share:Q", title="Share of posts (%)"),
    color=alt.Color("role:N", title=None),
    tooltip=["year", "role", alt.Tooltip("share", format=".1f")],
)
st.altair_chart(role_lines.properties(height=300), width="stretch")

st.header("What people say vs what the posts show")
st.write(
    "For each claim, the red chart is how often Hacker News comments about AI bring it up, "
    "and the blue chart is what the job posts show."
)
for claim in CLAIMS:
    st.subheader(claim["title"])
    st.write(claim["story"])
    talk_share = (talk[claim["talk"]] / talk["ai"] * 100).rename("talk").reset_index()
    measure = posts_measure(posts, claim["talk"]).rename("posts").reset_index()
    left, right = st.columns(2)
    left.altair_chart(line_chart(talk_share, "talk:Q", "Share of AI comments (%)", color="#e0605c"), width="stretch")
    right.altair_chart(line_chart(measure, "posts:Q", claim["posts_label"]), width="stretch")

st.header("Does AI pay more?")
st.write(
    "Only some posts list a salary, so this is a rough picture. Salaries went up over time, "
    "and jobs that build AI pay a bit more than the rest."
)
paid = posts[posts["salary_usd"].notna()]
if roles:
    paid = paid[paid["jev_role"].isin(roles)]
# Skip years with too few salaries to trust.
by_year = paid.groupby("year")["salary_usd"]
median = by_year.median()[by_year.size() >= 20].rename("salary").reset_index()
st.altair_chart(line_chart(median, "salary:Q", "Median salary (USD)"), width="stretch")
by_type = alt.Chart(paid).mark_boxplot(color="#4c9be8").encode(
    x=alt.X("jev_ai_type:N", title=None, axis=alt.Axis(labelAngle=0)),
    y=alt.Y("salary_usd:Q", title="Salary (USD)", scale=alt.Scale(domain=[0, 400_000], clamp=True)),
)
st.altair_chart(by_type.properties(height=300), width="stretch")
