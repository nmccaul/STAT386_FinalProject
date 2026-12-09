# STAT 386 Final Project: AI and Tech Hiring

Nathan McCauley and Will Westover. See `proposal.md` for the plan.

Project website: <https://nmccaul.github.io/STAT386_FinalProject/>

The final submitted version is release [v1.0](https://github.com/nmccaul/STAT386_FinalProject/releases/tag/v1.0).

We compare what Hacker News comments say AI is doing to tech jobs with what the monthly "Who is hiring?" posts show. The code is a Python package, `hiring_trends`, in `src/`. The scripts in `scripts/` and the dashboard in `app.py` import it.

## Install

You need [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/nmccaul/STAT386_FinalProject.git
cd STAT386_FinalProject
uv sync
uv run streamlit run app.py
```

`uv sync` installs the package and its dependencies from `uv.lock`. The dashboard reads the small files committed in `data/app/`, so it works right after cloning.

## Rebuild the data

Raw and processed data aren't committed, except a small snapshot in `data/snapshot/`: the list of threads we collected and every post's ID, month, company and header from our November 16, 2026 pull. The [data page](https://nmccaul.github.io/STAT386_FinalProject/data.html) explains it. To build the full data, run these from the project root:

```bash
uv run python scripts/collect_hn_jobs.py   # download every thread to data/raw/hn/
uv run python scripts/clean_hn_jobs.py     # one row per post in data/processed/hn_jobs.csv
uv run python scripts/collect_hn_talk.py   # monthly comment counts in data/raw/hn/talk_counts.csv
uv run python scripts/build_app_data.py    # dashboard data in data/app/
uv run python scripts/plot_role_change.py  # role change table for the dashboard
```

Collecting the job posts takes about 30 minutes and the talk counts take about 10 minutes. Both skip what they already have. The Jev labels in `data/labels/` are committed, so you don't need API keys. The sections below explain each step and the other analysis scripts.

## Using the package

```python
import pandas as pd
from hiring_trends import role_change, shares_by_year, parse_salary

posts = pd.read_csv("data/app/posts.csv.gz")  # committed, one row per labeled post
change = role_change(posts)                   # each role's share after vs before ChatGPT
shares = shares_by_year(posts, "jev_role")    # share of posts in each role by year
parse_salary("$120k - $160k | Remote")        # ("USD", 120000.0, 160000.0)
```

`job_posts()` and `salary_posts()` build these tables from `data/processed/`, so run the rebuild steps above first. Functions that read data take the file path as an argument, like `job_posts(jobs_csv="my_posts.csv")`. `hiring_trends.__all__` lists every public function.

## Job posts

```bash
uv run python scripts/collect_hn_jobs.py
uv run python scripts/clean_hn_jobs.py
```

The first downloads every Hacker News "Who is hiring?" thread to `data/raw/hn/`. It skips threads it already has, so you can stop and rerun it. The second writes `data/processed/hn_jobs.csv` with one row per post: month, company, header line, whether the header says remote, and the full text.

## Labels

Role, seniority and AI type for every post come from Jev, an LLM classifier. The labels are committed in `data/labels/jev_all.csv`, so you don't need to rerun this. To relabel, put `JEV_API_KEY` and `JEV_MODEL` in a `.env` file and run:

```bash
uv run python scripts/label_all.py
```

It takes about 30 minutes and picks up where it left off.

`scripts/label_sample.py` compares Jev to simple keyword rules (`src/hiring_trends/features.py`) on 400 posts. We used it to decide to go with Jev.

Jev's seniority label picks the most junior level a post mentions, so "senior engineers, also hiring interns" counted as intern. To fix that we asked an OpenAI model three new questions about every post: the main level, whether it hires anyone entry level, and whether it asks candidates to use AI coding tools. Those labels are in `data/labels/openai_labels.csv`. To rerun, put `OPENAI_API_KEY` in `.env` and run:

```bash
uv run python scripts/label_openai.py
```

It takes about 10 minutes. The AI tools label also catches some AI companies describing their product, so it runs a little high.

## Shares by year

```bash
uv run python scripts/job_shares.py
```

This drops posts Jev marked as not a job post and writes the share of posts by year for each role, seniority level and AI type to `data/processed/role_shares.csv`, `seniority_shares.csv` and `ai_type_shares.csv`. 2026 is a partial year.

## Role changes

```bash
uv run python scripts/plot_role_change.py
```

This compares each role's share of posts in 2023–26 to 2017–22, so 1 means the role moved with the market. It writes `data/processed/role_change.csv` with 95% confidence intervals, saves the chart to `figures/role_change.png`, and copies the table to `data/app/role_change.csv` for the dashboard.

The same companies post in thread after thread, so posts aren't independent. The intervals come from resampling companies 1,000 times instead of treating each post on its own. The company is the first part of each post's header, and almost every post has one.

AI engineer went from under half a percent of posts each year in 2017–22 to about 7% in 2025 and 2026. It started so small that the exact multiple changes a lot depending on which years you compare, so the takeaway is that it grew a lot, not the specific number.

## Salary

```bash
uv run python scripts/salary_coverage.py
```

We pull the first yearly salary out of each post with keyword rules in `features.py`, like `$120k - $160k`, `140K-$180K` or `£60,000 to £80,000`. A code after the amount sets the currency, so `$58,000 CAD` is CAD, and A$ or C$ aren't counted as US dollars. Amounts next to words like raised, seed, revenue, ARR or house are skipped, since those are funding rounds, sales or prices, not pay. So are amounts under 20,000 or over 1,000,000. We checked 30 posts by hand and the rules got about 28 right. The misses were mostly pay in another country written with a plain $.

For salary comparisons we only use US dollars and take the middle of each range. Pay is converted to 2026 dollars with the yearly consumer price index (CPI-U) from the Bureau of Labor Statistics. The 2026 value is our estimate. Some companies post the same job every month, so each company counts once per role and year.

Before about 2021 only a few percent of posts listed pay. After pay transparency laws in places like Colorado, New York and California, that went up to about a quarter. The posts that list pay now are also more often senior. So pay going up over time is mostly inflation plus a change in which posts list pay, not a real raise.

The script writes the share of posts with a salary, the median salary in today's and 2026 dollars, and the senior share of salaried posts by year to `data/processed/salary_coverage.csv`.

## Salary by AI type

```bash
uv run python scripts/plot_salary_ai_type.py
```

Compares the median salary for each AI type in 2017–22 and 2023–26, in 2026 dollars, with 95% bootstrap confidence intervals. Groups with fewer than 20 salaries are left out.

Jobs that build AI are much more often in San Francisco, and jobs with no AI are more often remote, so the raw gap is partly about place. The script also groups posts by the place in the header (SF Bay, NYC, Seattle, remote, other US and outside US) and compares building AI to no AI within each place. Since 2023, jobs that build AI pay about 9% more overall but only about 4 to 8% more in the same place.

It writes `data/processed/salary_by_ai_type.csv`, `data/processed/salary_by_place.csv` and `figures/salary_by_ai_type.png`.

## Salary by level and role

```bash
uv run python scripts/salary_by_group.py
```

Checks whether jobs that build AI pay more only because they're more senior, a different role or in a pricier place. For 2023–26 it compares the median salary in 2026 dollars of jobs that build AI and jobs with no AI within each level, role and place, keeping groups with at least 20 salaries on both sides. Building AI still pays a bit more in every group, but the gap is smaller than the overall one, and it only checks one of these at a time. It writes `data/processed/salary_by_group.csv` and `figures/salary_by_group.png`.

## Hacker News talk

```bash
uv run python scripts/collect_hn_talk.py
uv run python scripts/talk_shares.py
```

The first counts Hacker News comments each month for a few searches and saves them to `data/raw/hn/talk_counts.csv`. Each search lines up with a claim we compare to the job posts: AI in general, AI and juniors, AI replacing developers, vibe coding, AI engineers, and layoffs. The searches are in `src/hiring_trends/hn.py`. It runs through last month, takes about 10 minutes and skips months it already has. Counts come from Algolia search, so they're close but not exact.

Comments in the Who is hiring, Who wants to be hired and Freelancer threads are left out, since those are job ads and not people talking. Before we did this, more than half the "AI engineer" comments were job ads in most years.

Algolia can't search for one word or another, so for AI replacing developers we run a search for each mix of replace, replaces, replacing or replaced with developers, engineers, programmers, devs or coders, and count each comment once. It still misses other wordings, like "AI will take our jobs".

The second writes `data/processed/talk_shares.csv` with comments per 100,000 Hacker News items (comments and stories) for each search by year. 2011 starts in April.

## Do people agree?

Counting comments shows how much people talk about a claim, not whether they believe it. A lot of the comments that mention AI replacing developers are people pushing back, and many "AI junior" matches just compare an LLM to a junior dev.

So for four claims (AI is hurting junior jobs, AI will replace developers, vibe coding is how people build now, AI engineer is a hot job) we took a random sample of about 100 matching comments per year from 2023 to 2026 and had an OpenAI model label each one: agrees, disagrees, mixed or unsure, analogy or joke, or off topic. Comments in the "Who is hiring?" bot's threads are left out. Vibe coding only starts in 2025, and 2023 has fewer than 100 AI engineer comments.

```bash
uv run python scripts/label_stance.py
```

Put `OPENAI_API_KEY` in `.env` first. The labels are committed in `data/labels/stance.csv`, so you don't need to rerun this. Rerunning draws a new sample unless `data/raw/hn/stance_sample.csv` is still there.

What we found: people mostly disagree that AI will replace developers or that vibe coding is the way to build now. The junior jobs claim is the one people tend to agree with. Most "AI engineer" comments aren't about the job at all.

We checked the model by hand on a few comments and it mostly matched us. `data/labels/stance_check.csv` has 15 random comments per claim with a blank column for our own label.

## Claims vs posts

```bash
uv run python scripts/plot_claims.py
uv run python scripts/plot_role_lines.py
```

The first needs the talk counts from the section above. It puts each claim next to the job-post number it should move: AI and junior jobs vs the entry-level share of posts that state a level, AI replacing developers vs posts per month, vibe coding vs posts asking for AI tool use, and AI engineers vs AI engineer posts. Talk is comments per 100,000 Hacker News items. We don't use the share of comments that say "AI" because AI talk itself grew more than ten times from 2021 to 2026, and many comments about LLMs never say "AI". Talk starts in 2020 since most claims only get a few comments a month before that. It writes `data/processed/claims_vs_posts.csv` and `figures/claims_vs_posts.png`. The dashed line is ChatGPT's release.

The second saves `figures/role_lines.png`, each role's share of posts by year with the biggest movers highlighted.

Both start in 2015. Before that, many posts say "full time and interns" and Jev labels them intern, which inflates the entry-level share.

## Dashboard

```bash
uv run streamlit run app.py
```

Opens an interactive dashboard in your browser. It walks through which roles grew and shrank, what people say vs what the posts show, and salaries. You can filter by year, role and level. It reads the small committed files in `data/app/`, so it works from a fresh clone. To rebuild those files after changing the labels or talk counts, run `uv run python scripts/build_app_data.py` and `uv run python scripts/plot_role_change.py`. The role change chart doesn't follow the level filter.

## Website

The site source is in `site/` and builds into `docs/`, which GitHub Pages serves. Run a full render before pushing so `docs/` stays up to date.

```bash
uv run quarto render site
```

## Tests

```bash
uv run pytest
```

The tests in `tests/` check the salary parser, the header helpers and the share and role change functions on small made-up tables, so they don't need any data files.

## Layout

- `src/hiring_trends/hn.py`: download Hacker News threads and comment counts, and build the posts table
- `src/hiring_trends/features.py`: keyword rules for post text, including salaries
- `src/hiring_trends/jev.py`: Jev labels for role, seniority and AI type
- `src/hiring_trends/stance.py`: agree/disagree labels for comments
- `src/hiring_trends/analysis.py`: load the labeled posts and build the summary tables
- `data/app/`, `data/labels/`, `data/snapshot/`: committed data (see the data page for the dictionary)
- `scripts/`: one script per step
- `app.py`: the Streamlit dashboard
- `site/`: the project website (Quarto), built into `docs/`
- `tests/`: pytest tests for the package
