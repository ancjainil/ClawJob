# JobSearch Fullstack

Two main app directories:

- `Frontend/` → Next.js UI
- `Backend/` → Spring Boot API + tools

## Backend (Spring Boot)

```bash
cd Backend
mvn spring-boot:run
```

Runs on `http://localhost:8081`.

### Backend tests
```bash
cd Backend
mvn test
```

## Frontend (Next.js)

```bash
cd Frontend
npm install
npm run dev
```

Runs on `http://localhost:3000`.

If needed, set API base:

```bash
export NEXT_PUBLIC_API_BASE=http://localhost:8081
```

## Existing fetch pipeline

- `Backend/tools/job_fetcher.py`
- `Backend/tools/searxng-local/`
- DB: `/Users/openclawl/jobsearch/.openclaw/job_fetcher.db`

## API quick endpoints

- `GET /api/jobs?q=&status=&limit=200`
- `PATCH /api/jobs/{id}/status` with `{ "status": "saved|applied|rejected|new", "notes": "..." }`
- `GET /api/jobs/export.csv`
