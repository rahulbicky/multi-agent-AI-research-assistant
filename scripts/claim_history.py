"""
scripts/claim_history.py
========================
Recover history lost to Streamlit's per-session random user_id.

Identity is stored as the prefix of `composite_thread_id` ("<user>::<thread>")
and in `user_id` / `workspace_id` columns. This tool lists orphan identities
(thread counts + last activity) and can reassign chosen/all to a target id.
Backs up chatbot.db before writing.

Usage:
  python scripts/claim_history.py                       # dry-run: list orphans
  python scripts/claim_history.py --user <uid>          # claim one orphan
  python scripts/claim_history.py --all --user <target> # claim all orphans
  python scripts/claim_history.py --apply ...           # write (else dry-run)
"""
from __future__ import annotations

import argparse
import shutil
import sqlite3
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "chatbot.db"
VSTORES = ROOT / "data" / "vector_stores"
SEP = "::"


def _prefix(s):
    return s.split(SEP, 1)[0] if s and SEP in s else None


def orphan_summary(conn):
    counts: dict[str, tuple[int, str]] = {}
    for (ct, upd) in conn.execute("select composite_thread_id, updated_at from thread_titles"):
        u = _prefix(ct)
        if not u:
            continue
        n, last = counts.get(u, (0, upd or ""))
        counts[u] = (n + 1, max(last, upd or ""))
    return counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    conn = sqlite3.connect(DB)
    orphans = orphan_summary(conn)
    print(f"{'user_id':30} {'threads':>8}  last_activity")
    for u, (n, last) in sorted(orphans.items(), key=lambda kv: kv[1][1], reverse=True):
        print(f"{u:30} {n:>8}  {last}")

    if not (args.user or args.all):
        print("\nDry-run only. Pass --user <uid> or --all --user <target> --apply.")
        return
    target = args.user
    if args.all and not target:
        print("--all requires --user <target>")
        return
    victims = list(orphans) if args.all else [args.user]
    if not args.apply:
        print(f"\nDRY-RUN: would reassign {victims} → {target}. Re-run with --apply.")
        return

    ts = time.strftime("%Y%m%d_%H%M%S")
    backup = DB.with_name(f"chatbot.db.bak.{ts}")
    shutil.copy2(DB, backup)
    print(f"Backup → {backup.name}")

    for (t, cols) in [(r[0], [x[1] for x in conn.execute(f"PRAGMA table_info({r[0]})")])
                      for r in conn.execute("select name from sqlite_master where type='table'")]:
        for col in cols:
            if col in ("composite_thread_id", "thread_id", "parent_thread_id"):
                for v in victims:
                    conn.execute(f"UPDATE {t} SET {col}=REPLACE({col}, ?, ?) WHERE {col} LIKE ?",
                                 (v + SEP, target + SEP, v + SEP + "%"))
            elif col in ("user_id", "workspace_id"):
                for v in victims:
                    conn.execute(f"UPDATE {t} SET {col}=? WHERE {col}=?", (target, v))
    conn.commit()
    for v in victims:
        src = VSTORES / v
        if src.exists():
            (VSTORES / target).mkdir(exist_ok=True)
            for f in src.iterdir():
                shutil.copy2(f, VSTORES / target / f.name)
            print(f"Copied vector store {v} → {target}")
    print(f"Claimed {len(victims)} orphan(s) → {target}.")


if __name__ == "__main__":
    main()