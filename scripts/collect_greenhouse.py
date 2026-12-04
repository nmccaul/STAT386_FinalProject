import pandas as pd
import requests

from hiring_trends import greenhouse


def main():
    companies = pd.read_csv(greenhouse.COMPANIES_CSV)
    for slug in companies["slug"]:
        try:
            board = greenhouse.fetch_board(slug)
        except requests.RequestException as err:
            print(f"{slug}: failed ({err})")
            continue
        print(f"{slug}: {len(board['jobs'])} jobs (pulled {board['pulled']})")


if __name__ == "__main__":
    main()
