from hiring_trends import hn


def main():
    df = hn.jobs_table()
    hn.JOBS_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(hn.JOBS_CSV, index=False)
    print(f"Saved {len(df)} posts to {hn.JOBS_CSV}")


if __name__ == "__main__":
    main()
