# Job Fetcher CLI (Adapter Pattern)

This is a compliant adapter-based job ingestion CLI for **Indeed + Glassdoor**.

## What it does
- Takes human command text like:
  - `software entry level in last 24 hours`
- Parses query + time window.
- Runs per-source adapters (`IndeedAdapter`, `GlassdoorAdapter`) via one interface.
- Stores deduped results in SQLite.
- Can be called directly or by cron with the same command string.

## Setup

### Option A: SearXNG (free-first)
```bash
cd /Users/openclawl/.openclaw/workspace
export JOB_SEARCH_BACKEND="searxng"
# optional, defaults to https://searx.be/search
export SEARXNG_URL="https://searx.be/search"
python3 job_fetcher.py fetch "software entry level in last 24 hours" --sources indeed,glassdoor --limit 10
```

### Option B: Brave backend
```bash
cd /Users/openclawl/.openclaw/workspace
export JOB_SEARCH_BACKEND="brave"
export BRAVE_API_KEY="..."
python3 job_fetcher.py fetch "software entry level in last 24 hours" --sources indeed,glassdoor --limit 10
```

## Commands

### Fetch
```bash
python3 job_fetcher.py fetch "software entry level in last 24 hours" --sources indeed,glassdoor --limit 15
```

### Fetch JSON output
```bash
python3 job_fetcher.py fetch "software entry level in last 24 hours" --json
```

### List stored jobs
```bash
python3 job_fetcher.py list --limit 20
```

### Schedule add (writes to your user crontab)
```bash
python3 job_fetcher.py schedule add "software entry level in last 24 hours" --every 10m --sources indeed,glassdoor --limit 15 --json
```

### Schedule list
```bash
python3 job_fetcher.py schedule list
```

### Schedule remove
```bash
python3 job_fetcher.py schedule remove "software entry level in last 24 hours" --sources indeed,glassdoor
```

## Cron usage pattern

You can still use raw cron, but `schedule add` now generates the crontab line for you.
It tags entries with `# job_fetcher` so they can be listed/removed safely.

For scheduled runs, make sure your shell environment has the backend vars exported:

```bash
export JOB_SEARCH_BACKEND="searxng"   # or brave
export SEARXNG_URL="https://your-searxng-instance/search"  # optional for brave
export BRAVE_API_KEY="..."            # only needed for brave
```

## SearXNG note

Public SearXNG instances can return 403/429 due to abuse protection.
For reliable near-real-time scheduling, point `SEARXNG_URL` to your own instance.

## Notes
- This implementation uses a web-search adapter backend to avoid risky scraping flows.
- Add additional adapters by implementing `JobSourceAdapter.fetch()`.
- DB path defaults to `.openclaw/job_fetcher.db` and can be overridden with `JOB_FETCHER_DB`.
