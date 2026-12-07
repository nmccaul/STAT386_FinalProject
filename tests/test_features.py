from hiring_trends import clean_html, company_key, location, parse_salary, usd_salary


def test_parse_salary_range():
    assert parse_salary("Acme | Remote | $120k - $160k") == ("USD", 120000.0, 160000.0)


def test_parse_salary_other_currency():
    assert parse_salary("Acme | London | £50,000") == ("GBP", 50000.0, 50000.0)


def test_parse_salary_skips_hourly_and_missing():
    assert parse_salary("Contract, $40/hr") is None
    assert parse_salary("Great team, no pay listed") is None


def test_usd_salary_is_middle_of_range():
    assert usd_salary("$120k - $160k") == 140000.0
    assert usd_salary("€60k-€80k") is None


def test_header_helpers():
    assert company_key("Acme Inc | Backend | Remote") == "acme inc"
    assert location("Acme | San Francisco, CA") == "SF Bay"
    assert location("Acme | Berlin") == "outside US"


def test_clean_html():
    assert clean_html("<p>Hi &amp; bye</p>") == "Hi & bye"
