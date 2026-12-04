from hiring_trends.features import parse_salary


def test_range_with_k():
    assert parse_salary("Salary: $120k - $160k + equity") == ("USD", 120_000, 160_000)


def test_k_only_on_second_number():
    assert parse_salary("$120-160k") == ("USD", 120_000, 160_000)


def test_commas_and_to():
    assert parse_salary("£60,000 to £80,000") == ("GBP", 60_000, 80_000)


def test_single_number():
    assert parse_salary("Base pay €90k") == ("EUR", 90_000, 90_000)


def test_skips_hourly_and_funding():
    assert parse_salary("$50/hr contract, we raised $12M") is None
    assert parse_salary("$5M seed round. Pays $150k") == ("USD", 150_000, 150_000)


def test_no_salary():
    assert parse_salary("Senior engineer, remote, competitive pay") is None


def test_currency_code_after_amount():
    assert parse_salary("Pay Range $58,000—$63,000 CAD") == ("CAD", 58_000, 63_000)
    assert parse_salary("$150,000—$180,000 USD") == ("USD", 150_000, 180_000)
    assert parse_salary("$120k and equity") == ("USD", 120_000, 120_000)
    assert parse_salary("$200k OTE") == ("USD", 200_000, 200_000)


def test_currency_prefix():
    assert parse_salary("C$58,000 - C$63,000") == ("CAD", 58_000, 63_000)
    assert parse_salary("AU$120k") == ("AUD", 120_000, 120_000)
    assert parse_salary("US$150,000") == ("USD", 150_000, 150_000)
    assert parse_salary("SaaS $150k") == ("USD", 150_000, 150_000)
