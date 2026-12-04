from concurrent.futures import ThreadPoolExecutor
import pandas as pd

from hiring_trends import greenhouse, jev

OUT = jev.GREENHOUSE_LABELS_CSV
CHUNK = 1000
COLS = [f"jev_{q}{s}" for q in jev.QUESTIONS for s in ("", "_conf")]


def label(text):
    try:
        return jev.label_post(text)
    except Exception:
        return {}


def main(limit=None):
    jobs = pd.read_csv(greenhouse.JOBS_CSV)
    # Greenhouse text often doesn't repeat the title, so put it first.
    jobs["post"] = "Title: " + jobs["title"] + "\nLocation: " + jobs["location"].fillna("") + "\n\n" + jobs["text"].fillna("")
    done = pd.read_csv(OUT).dropna(subset=["jev_role"]) if OUT.exists() else pd.DataFrame(columns=["job_id"])
    if len(done):
        done.to_csv(OUT, index=False)
    else:
        OUT.unlink(missing_ok=True)
    todo = jobs[~jobs["job_id"].isin(done["job_id"])].reset_index(drop=True)
    if limit:
        todo = todo.head(limit)
    print(f"{len(done)} already labeled, {len(todo)} to go", flush=True)

    with ThreadPoolExecutor(max_workers=8) as pool:
        for start in range(0, len(todo), CHUNK):
            chunk = todo.iloc[start:start + CHUNK].reset_index(drop=True)
            labels = pd.DataFrame(list(pool.map(label, chunk["post"])), columns=COLS)
            out = pd.concat([chunk[["job_id"]], labels], axis=1)
            out.to_csv(OUT, mode="a", header=not OUT.exists(), index=False)
            print(f"{start + len(chunk)}/{len(todo)}", flush=True)

    failed = pd.read_csv(OUT)["jev_role"].isna().sum()
    print(f"Done. {failed} failed, rerun to retry them.")


if __name__ == "__main__":
    main()
