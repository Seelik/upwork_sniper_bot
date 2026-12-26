"""Run a reproducible job review with synthetic listings and canned AI replies."""

import sqlite3
from contextlib import chdir, closing
from tempfile import TemporaryDirectory

from ai_filter import is_job_matched
from bot import passes_prefilter
from database import add_job, init_db, is_job_exists, update_job_status

SAMPLES = [
    ("101", "Python invoice bot", "Paid Telegram integration", "Verdict: MATCHED"),
    ("102", "Python internship", "Unpaid position", None),
    ("103", "Mobile app", "Swift only", "Verdict: REJECTED"),
    ("101", "Python invoice bot", "Paid Telegram integration", None),
]


def main() -> None:
    print("Offline demo | Looking for paid Python work")
    with TemporaryDirectory() as folder, chdir(folder):
        init_db()
        for key, title, description, reply in SAMPLES:
            if is_job_exists(key):
                print(f"{title:22} duplicate skipped")
                continue
            if not passes_prefilter(title, description):
                reason = "keyword filter"
                status = "rejected"
            else:
                if reply is None:
                    raise ValueError("Unexpected request for a sample verdict")
                reason = reply
                status = "matched" if is_job_matched(reply, "en") else "rejected"
            add_job(key, title, f"https://example.org/{key}", "demo", status, reason, description)
            print(f"{title:22} {status} ({reason})")

        with closing(sqlite3.connect("jobs.db")) as db:
            rows = dict(db.execute("SELECT job_id, status FROM jobs"))
            if rows != {"101": "matched", "102": "rejected", "103": "rejected"}:
                raise RuntimeError("Unexpected shortlist")
            update_job_status("101", "applied")
            result = db.execute("SELECT status FROM jobs WHERE job_id = '101'").fetchone()
            if result != ("applied",):
                raise RuntimeError("Status change failed")
            print("Manual action simulated: marked #101 as applied. Nothing sent.")


if __name__ == "__main__":
    main()
