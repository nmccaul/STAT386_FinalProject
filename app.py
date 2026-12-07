import os

import altair as alt
import pandas as pd
import streamlit as st

from hiring_trends import analysis

CHATGPT = 2022.9
# Most claims have only a few comments a month before 2020.
TALK_START = 2020

# Each claim: what we search for in HN comments, how we measure it in posts, and what we found.
CLAIMS = [
    {
        "title": "AI is killing junior jobs",
        "talk": "ai_junior",
        "posts_label": "Posts hiring anyone entry level (%)",
        "story": "Hardly anyone talked about AI and junior jobs before 2022, and then it took off. "
                 "It is also the one claim where more commenters agree than disagree. But the share of posts hiring "
                 "anyone entry level fell before ChatGPT came out and has stayed flat since 2020.",
    },
    {
        "title": "AI is replacing developers",
        "talk": "ai_replace_developers",
        "posts_label": "Job posts per month",
        "story": "Talk about AI replacing developers grew every year after ChatGPT, but most comments that take "
                 "a side push back on it. Job posts did fall by about half, but the drop started in 2022 when "
                 "the hiring boom ended, so AI isn't the only explanation.",
    },
    {
        "title": "Everyone is vibe coding now",
        "talk": "vibe_coding",
        "posts_label": "Posts asking for AI coding tools (%)",
        "story": "Vibe coding went from nothing to the biggest topic here in 2025, though about twice as many "
                 "comments argue against it as for it. Posts asking candidates to use AI coding tools are "
                 "new too. Almost none did before 2025, and about 1 in 10 do now.",
    },
    {
        "title": "AI engineer is the new hot job",
        "talk": "ai_engineer",
        "posts_label": "AI engineer share of posts (%)",
        "story": "This is the opposite of the other claims. Once job ads are taken out, there isn't much talk "
                 "about AI engineers at all, but the posts grew a lot, from under half a percent to about 7%.",
    },
]


@st.cache_data
def load(updated):
    # updated is the file's last change time, so the cache resets when the data changes.
    posts = pd.read_csv("data/app/posts.csv.gz")
    talk = pd.read_csv("data/app/talk_counts.csv")
    talk["year"] = talk["month"].str[:4].astype(int)
    talk = talk.drop(columns="month").groupby("year").sum()
    return posts, talk


def line_chart(df, y, y_title, years, color="#4c9be8"):
    line = alt.Chart(df).mark_line(point=alt.OverlayMarkDef(color=color), color=color).encode(
        x=alt.X("year:Q", title=None, axis=alt.Axis(format="d"), scale=alt.Scale(domain=list(years))),
        y=alt.Y(y, title=y_title),
        tooltip=["year", alt.Tooltip(y, format=".2f")],
    )
    chatgpt = alt.Chart(pd.DataFrame({"year": [CHATGPT]})).mark_rule(strokeDash=[4, 4], color="gray").encode(x="year:Q")
    return (line + chatgpt).properties(height=250)


def posts_measure(posts, talk_col):
    if talk_col == "ai_junior":
        return analysis.entry_level_share(posts) * 100
    if talk_col == "ai_replace_developers":
        return analysis.posts_per_month(posts)
    if talk_col == "vibe_coding":
        return analysis.ai_tools_share(posts) * 100
    return (posts["jev_role"] == "AI engineer").groupby(posts["year"]).mean() * 100


st.set_page_config(page_title="AI and Tech Hiring", layout="wide")
posts, talk = load(os.path.getmtime("data/app/posts.csv.gz"))

with st.sidebar:
    years = st.slider("Years", 2011, 2026, (2015, 2026))
    roles = st.multiselect(
        "Roles", sorted(posts["jev_role"].unique()),
        default=["AI engineer", "ML engineer", "data scientist", "frontend", "mobile"],
    )
    levels = st.multiselect("Main level of the job", sorted(posts["main_level"].unique()), placeholder="All levels")

posts = posts[posts["year"].between(*years)]
talk = talk.loc[years[0]:years[1]]
if levels:
    posts = posts[posts["main_level"].isin(levels)]

st.title("What AI is doing to tech jobs")
st.write(
    "We compared what people on Hacker News say AI is doing to tech jobs with what the monthly "
    "\"Who is hiring?\" job posts actually show. The dashed line in each chart is when ChatGPT came out."
)
if posts.empty:
    st.warning("No posts match these filters. Try more years or levels.")
    st.stop()

st.header("Which jobs grew and which shrank")
st.write(
    "Each dot is a role's share of posts after ChatGPT compared to before. Anything right of the gray line "
    "grew faster than the job market, and anything left of it shrank. AI engineer grew the most by far."
)
# Precomputed by scripts/plot_role_change.py since the intervals resample companies.
change = pd.read_csv("data/app/role_change.csv").rename(columns={"jev_role": "role"})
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
if roles:
    st.altair_chart(role_lines.properties(height=300), width="stretch")
else:
    st.info("Pick at least one role in the sidebar to see it here.")

st.header("What people say vs what the posts show")
st.write(
    "For each claim, the red chart is how many Hacker News comments bring it up for every 100,000 "
    "comments and stories, starting in 2020. The blue chart is what the job posts show."
)
for claim in CLAIMS:
    st.subheader(claim["title"])
    st.write(claim["story"])
    recent = talk.loc[TALK_START:]
    rate = (recent[claim["talk"]] / recent["hn_items"] * 100_000).rename("talk").reset_index()
    measure = posts_measure(posts, claim["talk"]).rename("posts").reset_index()
    left, right = st.columns(2)
    left.altair_chart(line_chart(rate, "talk:Q", "Comments per 100,000 HN items", years, color="#e0605c"), width="stretch")
    right.altair_chart(line_chart(measure, "posts:Q", claim["posts_label"], years), width="stretch")

st.header("Does AI pay more?")
st.write(
    "Few posts listed a salary before pay transparency laws, so this is a rough picture. "
    "Salaries are in 2026 dollars, and a company that posts every month only counts once a year. "
    "Most of the rise in posted pay is inflation, and some of the rest is that more senior jobs list pay now."
)
paid = posts[posts["salary_2026usd"].notna()]
by_role = paid[paid["jev_role"].isin(roles)] if roles else paid
# Skip years with too few salaries to trust.
by_year = by_role.groupby("year")["salary_2026usd"]
median = by_year.median()[by_year.size() >= 20].rename("salary").reset_index()
st.altair_chart(line_chart(median, "salary:Q", "Median salary (2026 dollars)", years), width="stretch")

st.write(
    "Since 2023, jobs that build AI pay a bit more than jobs with no AI. Part of that is because more of them "
    "are in San Francisco. Compared in the same place, the gap gets smaller."
)
all_posts = load(os.path.getmtime("data/app/posts.csv.gz"))[0]
recent = all_posts[(all_posts["year"] >= 2023) & all_posts["salary_2026usd"].notna()]
ai_vs_none = recent[recent["jev_ai_type"].isin(["builds AI", "none"])]
groups = ai_vs_none.groupby(["location", "jev_ai_type"])["salary_2026usd"]
by_place = groups.median()[groups.size() >= 20].rename("salary").reset_index()
place_bars = alt.Chart(by_place).mark_bar().encode(
    x=alt.X("salary:Q", title="Median salary (2026 dollars)"),
    y=alt.Y("location:N", title=None),
    yOffset=alt.YOffset("jev_ai_type:N"),
    color=alt.Color("jev_ai_type:N", title=None, scale=alt.Scale(range=["#e07b39", "#aaaaaa"])),
    tooltip=["location", "jev_ai_type", alt.Tooltip("salary", format=",.0f")],
)
st.altair_chart(place_bars.properties(height=300), width="stretch")
