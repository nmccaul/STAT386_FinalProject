# STAT 386 Final Project: AI and Tech Hiring

Nathan McCauley and Will Westover. See `proposal.md` for the plan.

## Setup

You need [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/nmccaul/STAT386_FinalProject.git
cd STAT386_FinalProject
uv sync
```

Run every script from the project root. Raw and processed data aren't committed, so run the steps below in order.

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

## Shares by year

```bash
uv run python scripts/job_shares.py
```

This drops posts Jev marked as not a job post and writes the share of posts by year for each role, seniority level and AI type to `data/processed/role_shares.csv`, `seniority_shares.csv` and `ai_type_shares.csv`. 2026 is a partial year.

## Role changes

```bash
uv run python scripts/plot_role_change.py
```

This compares each role's share of posts in 2023–26 to 2017–22, so 1 means the role moved with the market. It writes `data/processed/role_change.csv` with 95% confidence intervals and saves the chart to `figures/role_change.png`.

## Salary

```bash
uv run python scripts/salary_coverage.py
```

This pulls the first yearly salary out of each post, like "$120k - $160k", and works out its currency, so "$58,000 CAD" counts as Canadian dollars. It skips very small or very large amounts so hourly pay and funding rounds don't count. It saves how many posts list a salary and the typical salary each year.

## Greenhouse

```bash
uv run python scripts/collect_greenhouse.py
uv run python scripts/clean_greenhouse.py
```

The first downloads every open job from the company boards in `data/greenhouse_companies.csv` to `data/raw/greenhouse/`. Jobs come down once they're filled, so it never overwrites a board it already has, and each file keeps the date it was pulled. The second writes `data/processed/greenhouse_jobs.csv` with one row per job: company, title, location, link, salary and the full text. It also writes the same table without the text to `data/greenhouse_jobs.csv.gz`, which is committed. Boards change every day, so that file is the snapshot the analysis uses.

Some jobs list a different salary range for each city. We take the first one, which is often the highest-paid city, so Greenhouse salaries lean a little high.

Jev labels each Greenhouse job with the same role, level and AI questions as the Hacker News posts. The labels are committed in `data/labels/jev_greenhouse.csv`. To redo them, run `uv run python scripts/label_greenhouse.py`. These boards list every job at the company, so jobs outside tech, like legal or recruiting, end up in the "other" role.

## Hacker News talk

```bash
uv run python scripts/collect_hn_talk.py
uv run python scripts/talk_shares.py
```

The first counts Hacker News comments each month for a few searches and saves them to `data/raw/hn/talk_counts.csv`. Each search lines up with a claim we compare to the job posts: AI in general, AI and juniors, AI replacing developers, vibe coding, AI engineers, and layoffs. The searches are `TALK_QUERIES` in `src/hiring_trends/hn.py`. It runs through last month, takes about 30 minutes and skips months it already has. Counts come from Algolia search, so they're close but not exact.

The second writes `data/processed/talk_shares.csv` with comments per 100,000 Hacker News items for each search by year. 2011 starts in April.

## Claims vs posts

```bash
uv run python scripts/plot_claims.py
uv run python scripts/plot_role_lines.py
```

The first needs the talk counts from the section below. It puts each claim next to the job-post number it should move: AI and junior jobs vs the entry-level share of posts that state a level, AI replacing developers vs posts per month, vibe coding vs posts asking for AI tool use, and AI engineers vs AI engineer posts. Talk is each search's share of comments that say "AI". It writes `data/processed/claims_vs_posts.csv` and `figures/claims_vs_posts.png`. The dashed line is ChatGPT's release.

The second saves `figures/role_lines.png`, each role's share of posts by year with the biggest movers highlighted.

Both start in 2015. Before that, many posts say "full time and interns" and Jev labels them intern, which inflates the entry-level share.

## Dashboard

```bash
uv run streamlit run app.py
```

Opens an interactive dashboard in your browser. It walks through which roles grew and shrank, what people say vs what the posts show, and salaries. You can filter by year, role and level. It reads the small committed files in `data/app/`, so it works from a fresh clone. To rebuild those files after changing the labels or talk counts, run `uv run python scripts/build_app_data.py`.

## Layout

- `src/hiring_trends/`: `hn.py` for Hacker News, `jev.py` for the labels, `analysis.py` for the summary tables, `features.py` for the keyword rules
- `scripts/`: one script per step
