# Library Database Management System

This DB 157B starter uses PostgreSQL and a local Streamlit interface. It supports catalog search, member registration, 14-day checkouts by copy, returns, and an overdue-loans report.

## Run on macOS

1. Open the extracted `library-dbms` folder in VS Code with **File → Open Folder**. Open **Terminal → New Terminal** and confirm `ls` shows `app.py`, `requirements.txt`, and the `sql` folder.
2. Install and start PostgreSQL and set up Python in the VS Code terminal. If `brew` is missing, install [Homebrew](https://brew.sh/) first and follow its shell setup instructions.

   ```bash
   brew install postgresql@17 python@3.12
   brew services start postgresql@17
   export PATH="$(brew --prefix postgresql@17)/bin:$PATH"
   export PGHOST=127.0.0.1

   python3.12 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   ```

3. Create and seed the demo database. Run these commands once for a fresh `library_db`.

   ```bash
   createdb library_db
   psql -X -v ON_ERROR_STOP=1 -1 -d library_db -f sql/schema.sql -f sql/seed.sql
   ```

4. Start the app and open [http://127.0.0.1:8501](http://127.0.0.1:8501) in your browser.

   ```bash
   python -m streamlit run app.py --server.address 127.0.0.1
   ```

Search for **Harbor**, then use **Checkout** to lend the available copy `B-0001`. Use **Returns** to return the same copy and check its availability in the catalog. **Overdue loans** starts with a separate seeded loan for copy `B-0002`.

Press **Control+C** to stop the app. To start it again in a new terminal, activate `.venv`, set `PGHOST`, and run the same Streamlit command. If you use an existing PostgreSQL instance, set `PGHOST`, `PGPORT`, and `PGUSER` to match it and set `PGDATABASE` if you created the demo database under a different name.

## Run the indexing experiment

From the project folder in a new VS Code terminal, run:

```bash
export PATH="$(brew --prefix postgresql@17)/bin:$PATH"
export PGHOST=127.0.0.1
source .venv/bin/activate
createdb library_benchmark
python benchmark.py
```

Create `library_benchmark` once. Run `python benchmark.py` again to repeat the test. The script builds temporary workloads inside transactions and rolls them back after measuring. Use an idle PostgreSQL instance for your report measurements.

The benchmark uses the overdue-loan filter with a fixed reporting date of December 1, 2026. It generates deterministic datasets of 10,000 and 100,000 loans, each with 95% returned, 3% current, and 2% overdue. At each size it measures the same query with baseline constraint indexes, a full B-tree on `due_date`, and a partial B-tree on `due_date` for open loans. Each setup has one warm-up and ten measured runs.

| Output | Contents |
|---|---|
| `results/summary.csv` | Six conditions with median execution time, returned row count, scan types, indexes used, and test index size |
| `results/plans.json` | Raw `EXPLAIN (ANALYZE, BUFFERS)` plans and the PostgreSQL version |

Use your measured results to make a chart and compare plans in the report. Check `indexes_used` to see whether PostgreSQL chose the test index or the constraint index on open loans. The timed query measures the loan lookup that drives the report. The app joins the results to show book titles, barcodes, and borrower names.

## Push to GitHub

For a new GitHub repository, run these commands from the project folder. Finish the browser sign-in when prompted. The command creates a private repository named `library-dbms`.

```bash
brew install gh
gh auth login --hostname github.com --git-protocol https --web
gh auth setup-git --hostname github.com

git init -b main
git add .
git diff --cached --stat
git commit -m "Start library database project"
gh repo create library-dbms --private --source=. --remote=origin --push
```

If Git asks for your author identity, set `git config user.name "Your Name"` and `git config user.email "your-email@example.com"` in this project, then retry the commit. If you already created a GitHub repository with commits, clone it first, copy the starter files into that clone, then commit and push from the clone.

After your first push, use `git add .`, `git commit -m "Describe your changes"`, and `git push` for updates.

## Project files

| File | Role |
|---|---|
| `app.py` | Streamlit interface and PostgreSQL calls |
| `sql/schema.sql` | Six tables, keys, constraints, catalog and loan views, checkout and return functions |
| `sql/seed.sql` | Fictional catalog, members, copies, and loans for the demo |
| `sql/benchmark_data.sql` | Reproducible synthetic dataset generator |
| `benchmark.py` | Controlled index comparison and result export |

For the final submission, add your ER diagram, measured benchmark results, 8–12 page report, and contribution statement to the repository. Prepare a 12–15 minute presentation with the app demo, schema, experiment, and findings.
