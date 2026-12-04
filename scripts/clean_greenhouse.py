from hiring_trends import greenhouse


def main():
    df = greenhouse.jobs_table()
    greenhouse.JOBS_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(greenhouse.JOBS_CSV, index=False)
    df.drop(columns="text").to_csv(greenhouse.SNAPSHOT_CSV, index=False)
    print(f"Saved {len(df)} jobs from {df['company'].nunique()} companies to {greenhouse.JOBS_CSV}")
    print(f"With a salary: {df['salary_low'].notna().mean():.0%}")


if __name__ == "__main__":
    main()
