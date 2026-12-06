import argparse
import csv
import json
from datetime import date
from pathlib import Path
from statistics import median
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.rows import dict_row


SQL_DIR = Path(__file__).resolve().parent / "sql"
REPORT_DATE = date(2026, 12, 1)
DATASET_SIZES = (10_000, 100_000)
INDEX_SETUPS = {
    "baseline": None,
    "full": "CREATE INDEX loans_due_experiment ON loans USING btree (due_date)",
    "partial": """
        CREATE INDEX loans_due_experiment ON loans USING btree (due_date)
        WHERE return_date IS NULL
    """,
}
EXPLAIN_QUERY = """
    EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
    SELECT loan_id, copy_id, member_id, due_date
    FROM loans
    WHERE return_date IS NULL AND due_date < %s
    ORDER BY due_date
"""


def explain(connection):
    row = connection.execute(EXPLAIN_QUERY, (REPORT_DATE,)).fetchone()
    return row["QUERY PLAN"][0]


def scan_details(node):
    kind = node["Node Type"]
    scans = {kind} if "Scan" in kind else set()
    indexes = {node["Index Name"]} if "Index Name" in node else set()
    for child in node.get("Plans", []):
        child_scans, child_indexes = scan_details(child)
        scans.update(child_scans)
        indexes.update(child_indexes)
    return scans, indexes


def run_dataset(connection, loan_count, trials):
    results = []
    namespace = sql.Identifier(f"benchmark_{uuid4().hex}")
    # Build and measure each dataset in its own schema and roll it back afterward.
    with connection.transaction(force_rollback=True):
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(namespace))
        connection.execute(sql.SQL("SET LOCAL search_path TO {}").format(namespace))
        connection.execute((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))
        connection.execute((SQL_DIR / "benchmark_data.sql").read_text(encoding="utf-8"))
        connection.execute("SELECT load_benchmark_data(%s, %s)", (loan_count, REPORT_DATE))
        connection.execute("ANALYZE loans")

        for setup, definition in INDEX_SETUPS.items():
            index_bytes = 0
            if definition:
                connection.execute(definition)
                index_bytes = connection.execute(
                    "SELECT pg_relation_size('loans_due_experiment') AS bytes"
                ).fetchone()["bytes"]

            explain(connection)
            plans = [explain(connection) for _ in range(trials)]
            median_ms = median(plan["Execution Time"] for plan in plans)
            representative = min(plans, key=lambda plan: abs(plan["Execution Time"] - median_ms))
            plan_root = representative["Plan"]
            scans, indexes = scan_details(plan_root)
            results.append({
                "summary": {
                    "loan_count": loan_count,
                    "setup": setup,
                    "overdue_rows": plan_root["Actual Rows"],
                    "median_execution_ms": round(median_ms, 4),
                    "scan_types": ", ".join(sorted(scans)),
                    "indexes_used": ", ".join(sorted(indexes)),
                    "test_index_bytes": index_bytes,
                },
                "plans": plans,
            })
            if definition:
                connection.execute("DROP INDEX loans_due_experiment")

    return results


def main():
    parser = argparse.ArgumentParser(description="Measure index performance for the overdue-loans query.")
    parser.add_argument("--database", default="library_benchmark")
    parser.add_argument("--trials", type=int, default=10)
    parser.add_argument("--output", type=Path, default=Path("results"))
    args = parser.parse_args()
    if args.trials < 1:
        parser.error("--trials must be at least 1")

    datasets = []
    with psycopg.connect(
        dbname=args.database,
        connect_timeout=5,
        autocommit=True,
        row_factory=dict_row,
        prepare_threshold=None,
    ) as connection:
        version = connection.execute("SELECT version() AS version").fetchone()["version"]
        for size in DATASET_SIZES:
            print(f"Benchmarking {size:,} loans...", flush=True)
            datasets.extend(run_dataset(connection, size, args.trials))

    args.output.mkdir(parents=True, exist_ok=True)
    summaries = [dataset["summary"] for dataset in datasets]
    with (args.output / "summary.csv").open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(summaries[0]))
        writer.writeheader()
        writer.writerows(summaries)

    report = {
        "postgresql": version,
        "report_date": REPORT_DATE.isoformat(),
        "trials_per_setup": args.trials,
        "results": datasets,
    }
    (args.output / "plans.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Saved summary.csv and plans.json to {args.output}")


if __name__ == "__main__":
    main()
