"""Collect, clean, label and analyze Hacker News "Who is hiring?" posts.

Modules:
    hn: download job posts and comment counts from Hacker News.
    features: keyword rules for post text, including salaries.
    jev: label posts with the Jev classifier.
    stance: label whether comments agree with a claim about AI.
    analysis: load the labeled posts and build the summary tables.
"""

from hiring_trends.features import ai_type, clean_html, mentions, parse_salary, roles, seniority, usd_salary
from hiring_trends.hn import fetch_thread, find_hiring_threads, jobs_table, talk_counts, thread_posts
from hiring_trends.jev import label_post
from hiring_trends.stance import candidates, label_comment, whoishiring_story_ids
from hiring_trends.analysis import (
    ai_tools_share,
    claim_talk,
    company_key,
    entry_level_share,
    job_posts,
    location,
    median_ci,
    posts_per_month,
    role_change,
    salary_posts,
    shares_by_year,
)

__all__ = [
    # Cleaning and wrangling
    "find_hiring_threads",
    "fetch_thread",
    "thread_posts",
    "jobs_table",
    "talk_counts",
    "clean_html",
    "mentions",
    "seniority",
    "roles",
    "ai_type",
    "parse_salary",
    "usd_salary",
    "label_post",
    "whoishiring_story_ids",
    "candidates",
    "label_comment",
    "company_key",
    "location",
    "job_posts",
    "salary_posts",
    # Analysis
    "shares_by_year",
    "role_change",
    "entry_level_share",
    "ai_tools_share",
    "posts_per_month",
    "claim_talk",
    "median_ci",
]
