#!/usr/bin/env python3
"""List existing evidence and remaining capture tasks. This script does not modify files."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
IMAGES = {
    "Database design": ["01-database-design/er-diagram.png", "01-database-design/pgadmin-table-structure.png"],
    "Core queries": ["02-core-queries/event-reports.png", "02-core-queries/participant-directory.png"],
    "Advanced queries": ["03-advanced-queries/event-rankings.png", "03-advanced-queries/explain-plan.png"],
    "Indexes and performance (later)": ["03-indexes/index-performance.png"],
    "Transactions": ["04-transactions/transaction-checks.png"],
    "Backend": ["05-backend/api-test-results.png", "05-backend/api-data-in-pgadmin.png"],
    "Interface (Step 04)": ["06-interface/login.png", "06-interface/events.png", "06-interface/tickets.png", "06-interface/networking.png"],
    "Security (Step 05)": ["07-security/parameterized-search.png", "07-security/sql-injection-test.png"],
    "Backup (Step 06)": ["08-backup-restore/restore-verification.png"],
    "Demo video (Step 07)": ["09-demo-video/demo-video-cover.png"],
}
LOGS = [
    "step01-schema-session.txt", "step01-smoke-test.txt", "step02-seed-session.txt",
    "step02-transactions-session.txt", "step02-query-results.txt", "step02-transaction-tests.txt", "step03-backend-tests.txt"
]

def main():
    print("EventLink evidence audit (file existence only, not proof of test correctness)\n")
    for heading, names in IMAGES.items():
        print(heading)
        for name in names:
            path = ROOT / 'output/screenshots' / name
            print(f"  {'FOUND' if path.is_file() else 'TODO '}  {name}")
    print("\nRun logs")
    for filename in LOGS:
        path = ROOT / 'output/logs' / filename
        print(f"  {'FOUND' if path.is_file() else 'TODO '}  {filename}")
    print("\nNote: Step 04–07 evidence is expected to be missing until those features are implemented.")

if __name__ == '__main__':
    main()
