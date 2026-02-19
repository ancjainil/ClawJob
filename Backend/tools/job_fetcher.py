#!/usr/bin/env python3
import argparse
import dataclasses
import datetime as dt
import hashlib
import json
import os
import re
import shlex
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from abc import ABC, abstractmethod
from typing import Iterable, List, Optional

DB_PATH = os.getenv("JOB_FETCHER_DB", "/Users/openclawl/jobsearch/.openclaw/job_fetcher.db")
BRAVE_API = "https://api.search.brave.com/res/v1/web/search"
SCHEDULE_TAG = "# job_fetcher"
DEFAULT_SEARXNG_URL = "https://searx.be/search"
DEFAULT_LOCATION = os.getenv("JOB_LOCATION", "Canada")
DEFAULT_SOURCES = "indeed,glassdoor,linkedin,wellfound,monster,ziprecruiter,workopolis,jobbank,greenhouse,lever"
TECH_QUERIES = [
    "software engineer",
    "machine learning engineer",
    "ml engineer",
    "data engineer",
    "data scientist",
    "cloud engineer",
    "devops engineer",
    "site reliability engineer",
    "technical consultant",
    "solutions architect",
    "forward deployed engineer",
    "technical support engineer",
    "tech support",
    "application support analyst",
    "it support specialist",
    "backend engineer",
    "frontend engineer",
    "full stack engineer",
    "qa engineer",
    "security engineer",
]


@dataclasses.dataclass
class SearchIntent:
    query: str
    since_hours: int


@dataclasses.dataclass
class Job:
    source: str
    title: str
    company: str
    location: str
    url: str
    snippet: str
    posted_hint: str
    fetched_at: str


class JobSourceAdapter(ABC):
    source_name: str

    @abstractmethod
    def fetch(self, intent: SearchIntent, limit: int = 20) -> List[Job]:
        raise NotImplementedError


class SearchBackend:
    def search(self, q: str, since_hours: int, limit: int) -> List[dict]:
        raise NotImplementedError


class BraveBackend(SearchBackend):
    def _freshness_for_hours(self, hours: int) -> str:
        if hours <= 24:
            return "pd"
        if hours <= 24 * 7:
            return "pw"
        if hours <= 24 * 30:
            return "pm"
        return "py"

    def search(self, q: str, since_hours: int, limit: int) -> List[dict]:
        api_key = os.getenv("BRAVE_API_KEY")
        if not api_key:
            raise RuntimeError("Missing BRAVE_API_KEY. Set it, or use JOB_SEARCH_BACKEND=searxng.")

        params = urllib.parse.urlencode(
            {
                "q": q,
                "count": min(max(limit, 1), 20),
                "freshness": self._freshness_for_hours(since_hours),
                "search_lang": "en",
                "country": "CA",
            }
        )
        req = urllib.request.Request(
            f"{BRAVE_API}?{params}",
            headers={"Accept": "application/json", "X-Subscription-Token": api_key},
        )
        with urllib.request.urlopen(req, timeout=30) as res:
            payload = json.loads(res.read().decode("utf-8"))
        return payload.get("web", {}).get("results", [])


class SearxngBackend(SearchBackend):
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    def search(self, q: str, since_hours: int, limit: int) -> List[dict]:
        params = urllib.parse.urlencode(
            {
                "q": q,
                "format": "json",
                "categories": "general",
                "language": "en-CA",
            }
        )
        req = urllib.request.Request(f"{self.base_url}?{params}", headers={"Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                payload = json.loads(res.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                raise RuntimeError(
                    f"SearXNG HTTP error: {e.code}. Public instance blocked/rate-limited this request; set SEARXNG_URL to your own instance."
                ) from e
            raise RuntimeError(f"SearXNG HTTP error: {e.code}") from e

        out: List[dict] = []
        for r in payload.get("results", [])[: min(max(limit, 1), 50)]:
            out.append(
                {
                    "title": r.get("title", ""),
                    "url": r.get("url", ""),
                    "description": r.get("content", ""),
                    "age": "",
                }
            )
        return out


class SearchClientMixin:
    site_domain: str

    def _backend(self) -> SearchBackend:
        selected = os.getenv("JOB_SEARCH_BACKEND", "searxng").strip().lower()
        if selected == "searxng":
            return SearxngBackend(os.getenv("SEARXNG_URL", DEFAULT_SEARXNG_URL))
        if selected == "brave":
            return BraveBackend()
        raise RuntimeError(f"Unsupported JOB_SEARCH_BACKEND={selected}. Use brave or searxng.")

    def _search(self, query: str, since_hours: int, limit: int = 20) -> List[dict]:
        q = f"site:{self.site_domain} jobs {query} in {DEFAULT_LOCATION}".strip()
        return self._backend().search(q=q, since_hours=since_hours, limit=limit)


class SiteAdapter(JobSourceAdapter, SearchClientMixin):
    def __init__(self, source_name: str, site_domain: str):
        self.source_name = source_name
        self.site_domain = site_domain

    def fetch(self, intent: SearchIntent, limit: int = 20) -> List[Job]:
        rows = self._search(intent.query, intent.since_hours, limit=limit)
        now = dt.datetime.now(dt.timezone.utc).isoformat()
        return [
            Job(
                source=self.source_name,
                title=r.get("title", ""),
                company="",
                location=DEFAULT_LOCATION,
                url=r.get("url", ""),
                snippet=r.get("description", ""),
                posted_hint=r.get("age", ""),
                fetched_at=now,
            )
            for r in rows
        ]


def parse_human_command(text: str) -> SearchIntent:
    text = text.strip()
    m = re.search(r"^(.*?)\s+in\s+last\s+(\d+)\s+(hour|hours|day|days)$", text, re.I)
    if not m:
        return SearchIntent(query=text, since_hours=24)

    query = m.group(1).strip()
    n = int(m.group(2))
    unit = m.group(3).lower()
    hours = n * 24 if unit.startswith("day") else n
    return SearchIntent(query=query, since_hours=hours)


def connect_db(path: str) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS jobs (
          id TEXT PRIMARY KEY,
          source TEXT NOT NULL,
          title TEXT,
          company TEXT,
          location TEXT,
          url TEXT NOT NULL,
          snippet TEXT,
          posted_hint TEXT,
          fetched_at TEXT NOT NULL,
          first_seen_at TEXT NOT NULL,
          last_seen_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS runs (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          run_at TEXT NOT NULL,
          command TEXT NOT NULL,
          sources TEXT NOT NULL,
          total_found INTEGER NOT NULL,
          new_found INTEGER NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def job_id(job: Job) -> str:
    return hashlib.sha256(f"{job.source}|{job.url}".encode("utf-8")).hexdigest()


def upsert_jobs(conn: sqlite3.Connection, jobs: Iterable[Job]) -> int:
    new_count = 0
    for j in jobs:
        jid = job_id(j)
        now = j.fetched_at
        row = conn.execute("SELECT id FROM jobs WHERE id=?", (jid,)).fetchone()
        if row:
            conn.execute("UPDATE jobs SET last_seen_at=?, snippet=?, posted_hint=? WHERE id=?", (now, j.snippet, j.posted_hint, jid))
        else:
            conn.execute(
                """
                INSERT INTO jobs (id, source, title, company, location, url, snippet, posted_hint, fetched_at, first_seen_at, last_seen_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (jid, j.source, j.title, j.company, j.location, j.url, j.snippet, j.posted_hint, now, now, now),
            )
            new_count += 1
    conn.commit()
    return new_count


def adapter_registry():
    return {
        "indeed": SiteAdapter("indeed", "indeed.com"),
        "glassdoor": SiteAdapter("glassdoor", "glassdoor.com"),
        "linkedin": SiteAdapter("linkedin", "linkedin.com"),
        "wellfound": SiteAdapter("wellfound", "wellfound.com"),
        "monster": SiteAdapter("monster", "monster.ca"),
        "ziprecruiter": SiteAdapter("ziprecruiter", "ziprecruiter.com"),
        "workopolis": SiteAdapter("workopolis", "workopolis.com"),
        "jobbank": SiteAdapter("jobbank", "jobbank.gc.ca"),
        "greenhouse": SiteAdapter("greenhouse", "boards.greenhouse.io"),
        "lever": SiteAdapter("lever", "jobs.lever.co"),
    }


def run_fetch(command_text: str, sources: List[str], limit: int, as_json: bool) -> int:
    intent = parse_human_command(command_text)
    reg = adapter_registry()
    adapters: List[JobSourceAdapter] = []
    for s in sources:
        if s not in reg:
            raise ValueError(f"Unknown source: {s}. Allowed: {', '.join(reg.keys())}")
        adapters.append(reg[s])

    all_jobs: List[Job] = []
    for a in adapters:
        all_jobs.extend(a.fetch(intent, limit=limit))

    conn = connect_db(DB_PATH)
    new_count = upsert_jobs(conn, all_jobs)
    conn.execute(
        "INSERT INTO runs (run_at, command, sources, total_found, new_found) VALUES (?, ?, ?, ?, ?)",
        (dt.datetime.now(dt.timezone.utc).isoformat(), command_text, ",".join(sources), len(all_jobs), new_count),
    )
    conn.commit()

    if as_json:
        print(json.dumps({"command": command_text, "intent": dataclasses.asdict(intent), "sources": sources, "total_found": len(all_jobs), "new_found": new_count, "jobs": [dataclasses.asdict(j) for j in all_jobs]}, indent=2))
    else:
        print(f"Query: {intent.query} | Window: last {intent.since_hours}h | Location: {DEFAULT_LOCATION}")
        print(f"Sources: {', '.join(sources)}")
        print(f"Found: {len(all_jobs)} | New: {new_count}")
        for j in all_jobs[: min(len(all_jobs), 25)]:
            print(f"- [{j.source}] {j.title} :: {j.url}")

    return 0


def run_list(limit: int) -> int:
    conn = connect_db(DB_PATH)
    rows = conn.execute(
        "SELECT source, title, url, first_seen_at, last_seen_at FROM jobs ORDER BY last_seen_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    for r in rows:
        print(f"[{r[0]}] {r[1]}\n  {r[2]}\n  first_seen={r[3]} last_seen={r[4]}\n")
    return 0


def run_fetch_tech(sources: List[str], limit: int, since_hours: int, as_json: bool) -> int:
    total = 0
    created = 0
    for q in TECH_QUERIES:
        command_text = f"{q} in last {since_hours} hours"
        intent = parse_human_command(command_text)
        reg = adapter_registry()
        adapters: List[JobSourceAdapter] = []
        for s in sources:
            if s not in reg:
                raise ValueError(f"Unknown source: {s}. Allowed: {', '.join(reg.keys())}")
            adapters.append(reg[s])

        all_jobs: List[Job] = []
        for a in adapters:
            all_jobs.extend(a.fetch(intent, limit=limit))

        conn = connect_db(DB_PATH)
        new_count = upsert_jobs(conn, all_jobs)
        conn.execute(
            "INSERT INTO runs (run_at, command, sources, total_found, new_found) VALUES (?, ?, ?, ?, ?)",
            (dt.datetime.now(dt.timezone.utc).isoformat(), command_text, ",".join(sources), len(all_jobs), new_count),
        )
        conn.commit()
        total += len(all_jobs)
        created += new_count

    if as_json:
        print(json.dumps({"mode": "fetch-tech", "queries": TECH_QUERIES, "sources": sources, "total_found": total, "new_found": created}, indent=2))
    else:
        print(f"Tech sweep complete | Location: {DEFAULT_LOCATION}")
        print(f"Queries: {len(TECH_QUERIES)} | Sources: {', '.join(sources)}")
        print(f"Found: {total} | New: {created}")
    return 0


def every_to_cron(expr: str) -> str:
    m = re.match(r"^(\d+)([mh])$", expr.strip().lower())
    if not m:
        raise ValueError("--every must look like 5m, 10m, 1h, 2h")
    n = int(m.group(1))
    unit = m.group(2)
    if n <= 0:
        raise ValueError("--every interval must be > 0")
    if unit == "m":
        if n > 59:
            raise ValueError("minute interval must be <= 59")
        return f"*/{n} * * * *"
    if n > 23:
        raise ValueError("hour interval must be <= 23")
    return f"0 */{n} * * *"


def _read_crontab_lines() -> List[str]:
    res = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    if res.returncode != 0:
        if "no crontab" in (res.stderr or "").lower():
            return []
        raise RuntimeError(res.stderr.strip() or "failed to read crontab")
    return [line.rstrip("\n") for line in res.stdout.splitlines()]


def _write_crontab_lines(lines: List[str]) -> None:
    res = subprocess.run(["crontab", "-"], input="\n".join(lines).rstrip() + "\n", text=True, capture_output=True)
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or "failed to write crontab")


def build_schedule_line(query: str, sources: List[str], limit: int, as_json: bool, every: str, python_bin: str) -> str:
    cron_expr = every_to_cron(every)
    workspace = os.path.abspath(os.getcwd())
    script = os.path.join(workspace, "job_fetcher.py")
    src = ",".join(sources)
    json_flag = "--json" if as_json else ""
    cmd = (
        f"cd {shlex.quote(workspace)} && "
        f"JOB_SEARCH_BACKEND=\"$JOB_SEARCH_BACKEND\" "
        f"SEARXNG_URL=\"$SEARXNG_URL\" "
        f"BRAVE_API_KEY=\"$BRAVE_API_KEY\" "
        f"JOB_LOCATION=\"$JOB_LOCATION\" "
        f"{shlex.quote(python_bin)} {shlex.quote(script)} fetch {shlex.quote(query)} --sources {shlex.quote(src)} --limit {limit} {json_flag}"
    ).strip()
    signature = f"query={query}|sources={src}"
    return f"{cron_expr} {cmd} {SCHEDULE_TAG} {signature}"


def run_schedule_add(query: str, sources: List[str], limit: int, as_json: bool, every: str, python_bin: str) -> int:
    lines = _read_crontab_lines()
    signature = f"query={query}|sources={','.join(sources)}"
    filtered = [ln for ln in lines if not (SCHEDULE_TAG in ln and signature in ln)]
    filtered.append(build_schedule_line(query, sources, limit, as_json, every, python_bin))
    _write_crontab_lines(filtered)
    print("Added/updated schedule:")
    print(filtered[-1])
    return 0


def run_schedule_list() -> int:
    matches = [ln for ln in _read_crontab_lines() if SCHEDULE_TAG in ln]
    if not matches:
        print("No job_fetcher schedules found.")
        return 0
    for ln in matches:
        print(ln)
    return 0


def run_schedule_remove(query: str, sources: List[str]) -> int:
    lines = _read_crontab_lines()
    signature = f"query={query}|sources={','.join(sources)}"
    kept = [ln for ln in lines if not (SCHEDULE_TAG in ln and signature in ln)]
    removed = len(lines) - len(kept)
    if removed > 0:
        _write_crontab_lines(kept)
    print(f"Removed {removed} matching schedule(s).")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Job fetcher with multi-adapter pattern (Canada-focused)")
    sub = p.add_subparsers(dest="cmd", required=True)

    pf = sub.add_parser("fetch", help="Fetch jobs from selected adapters")
    pf.add_argument("query", help='e.g. "software entry level in last 24 hours"')
    pf.add_argument("--sources", default=DEFAULT_SOURCES, help=f"Comma list (default: {DEFAULT_SOURCES})")
    pf.add_argument("--limit", type=int, default=10)
    pf.add_argument("--json", action="store_true")

    pft = sub.add_parser("fetch-tech", help="Sweep all major tech role queries")
    pft.add_argument("--sources", default=DEFAULT_SOURCES, help=f"Comma list (default: {DEFAULT_SOURCES})")
    pft.add_argument("--limit", type=int, default=5)
    pft.add_argument("--since-hours", type=int, default=24)
    pft.add_argument("--json", action="store_true")

    pl = sub.add_parser("list", help="List saved jobs")
    pl.add_argument("--limit", type=int, default=20)

    ps = sub.add_parser("schedule", help="Manage cron schedule for fetch commands")
    ps_sub = ps.add_subparsers(dest="schedule_cmd", required=True)

    psa = ps_sub.add_parser("add", help="Add/update a scheduled fetch")
    psa.add_argument("query", help='e.g. "software entry level in last 24 hours"')
    psa.add_argument("--every", required=True, help="Interval: 5m, 10m, 1h, 2h")
    psa.add_argument("--sources", default=DEFAULT_SOURCES, help=f"Comma list (default: {DEFAULT_SOURCES})")
    psa.add_argument("--limit", type=int, default=10)
    psa.add_argument("--json", action="store_true")
    psa.add_argument("--python", default=sys.executable, help="Python binary path")

    ps_sub.add_parser("list", help="List scheduled job_fetcher cron entries")

    psr = ps_sub.add_parser("remove", help="Remove schedule by query + sources signature")
    psr.add_argument("query", help="exact query used in schedule add")
    psr.add_argument("--sources", default=DEFAULT_SOURCES, help=f"Comma list (default: {DEFAULT_SOURCES})")

    return p


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.cmd == "fetch":
            sources = [s.strip().lower() for s in args.sources.split(",") if s.strip()]
            return run_fetch(args.query, sources=sources, limit=args.limit, as_json=args.json)
        if args.cmd == "list":
            return run_list(args.limit)
        if args.cmd == "fetch-tech":
            sources = [s.strip().lower() for s in args.sources.split(",") if s.strip()]
            return run_fetch_tech(sources=sources, limit=args.limit, since_hours=args.since_hours, as_json=args.json)
        if args.cmd == "schedule":
            if args.schedule_cmd == "add":
                sources = [s.strip().lower() for s in args.sources.split(",") if s.strip()]
                return run_schedule_add(args.query, sources, args.limit, args.json, args.every, args.python)
            if args.schedule_cmd == "list":
                return run_schedule_list()
            if args.schedule_cmd == "remove":
                sources = [s.strip().lower() for s in args.sources.split(",") if s.strip()]
                return run_schedule_remove(args.query, sources)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
