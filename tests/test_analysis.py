import pandas as pd
import pytest

from hiring_trends import entry_level_share, role_change, shares_by_year


def make_posts():
    # 40 posts a year from 40 companies. AI engineer goes from 1 in 4 posts to 1 in 2.
    before = ["AI engineer", "frontend", "frontend", "backend"] * 10
    after = ["AI engineer", "AI engineer", "frontend", "backend"] * 10
    rows = []
    for year, roles in [(2020, before), (2024, after)]:
        for i, role in enumerate(roles):
            rows.append({"post_id": len(rows), "year": year, "jev_role": role,
                         "company": f"company {i}", "hires_entry_level": i % 4 == 0})
    return pd.DataFrame(rows)


def test_shares_by_year():
    shares = shares_by_year(make_posts(), "jev_role")
    assert shares.loc[2020, "AI engineer"] == pytest.approx(0.25)
    assert shares.loc[2024, "AI engineer"] == pytest.approx(0.5)
    assert shares.loc[2020, "posts"] == 40


def test_entry_level_share():
    assert entry_level_share(make_posts()).tolist() == [0.25, 0.25]


def test_role_change_ratio():
    change = role_change(make_posts(), before=(2020, 2020), after=(2024, 2024), reps=50)
    assert change.loc["AI engineer", "ratio"] == pytest.approx(2.0)
    assert change.loc["frontend", "ratio"] == pytest.approx(0.5)
    assert change.loc["AI engineer", "low"] < 2.0 < change.loc["AI engineer", "high"]
