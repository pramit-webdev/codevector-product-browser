# CodeVector Product Browser

A FastAPI/PostgreSQL backend and responsive catalogue UI for browsing 200,000
products newest-first, with category filtering and pagination that remains
stable while products are inserted or updated.

## Why this design

The API uses **keyset (cursor) pagination** over the deterministic ordering:

```text
created_at DESC, id DESC
```

Unlike `OFFSET`, fetching a later page does not scan and discard every earlier
row, so performance does not degrade linearly with page depth. The matching
PostgreSQL indexes are:

```text
(created_at DESC, id DESC)
(category, created_at DESC, id DESC)
```

The first request captures the database time as a snapshot boundary. That value
is carried in a signed, opaque cursor, and later pages exclude products created
after it. Therefore, new inserts cannot shift the active result set. The last
`created_at` and `id` form the keyset boundary, preventing duplicates and gaps.

Updates to `name`, `price`, and `updated_at` do not alter ordering, so they also
cannot shift pages. This project treats `created_at` and `category` as immutable.
If category changes had to be supported during a browse while guaranteeing the
historical category result set, I would add temporal product versions or persist
server-side snapshots. A normal stateless cursor cannot recreate old category
membership after a row changes.

## Run locally

Requirements: Docker and Docker Compose.

```bash
docker compose up --build -d
docker compose exec api python -m scripts.seed --count 200000 --clear
```

Open:

- API documentation: <http://localhost:8000/docs>
- Health check: <http://localhost:8000/health>
- Product catalogue: <http://localhost:8000>

Example requests:

```bash
curl 'http://localhost:8000/products?limit=20'
curl 'http://localhost:8000/products?category=books&limit=20'
```

Use the returned `next_cursor` unchanged on the next request:

```bash
curl 'http://localhost:8000/products?category=books&limit=20&cursor=...'
```

The category is embedded in the signed cursor, so changing it between pages is
rejected.

## Seed strategy

The seed command uses PostgreSQL `generate_series` and one `INSERT ... SELECT`
statement. It does not make 200,000 application/database round trips.

## Run tests

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
```

Tests cover cursor signing and a complete browse where a new product is inserted
and an existing product is updated between page requests.

## Postman

Import `postman/CodeVector-Product-Browser.postman_collection.json` into Postman.
It targets the live Render deployment by default. Run the collection in order so
the first-page request captures a cursor for the second-page duplicate check.
Change the `baseUrl` collection variable to `http://localhost:8000` for local
testing.

## API response

```json
{
  "items": [
    {
      "id": "f18869d4-3f87-426d-aa95-9c53ecfce2ca",
      "name": "Product 1",
      "category": "books",
      "price": "42.50",
      "created_at": "2026-01-01T10:00:00Z",
      "updated_at": "2026-01-01T10:00:00Z"
    }
  ],
  "next_cursor": "opaque-signed-value",
  "has_more": true
}
```

## Deploy with Supabase and Render

### 1. Create the Supabase database

Create a free Supabase project. In its dashboard, open **Connect** and copy the
**Session pooler** connection string (port `5432`). This endpoint supports IPv4,
which is the safest choice for a persistent Render web service on the free
Supabase plan. Do not use the direct connection URL unless your runtime has IPv6
connectivity.

The URL resembles:

```text
postgresql://postgres.PROJECT_REF:PASSWORD@aws-REGION.pooler.supabase.com:5432/postgres
```

If the password contains special URL characters, use the exact encoded URL
provided by Supabase.

### 2. Deploy the API and UI to Render

Push this repository to GitHub, then either:

- choose **New → Blueprint** in Render and select the repository; Render reads
  `render.yaml`, or
- create a **Web Service**, choose the repository, and set Language to Docker.

Set `DATABASE_URL` to the Supabase Session pooler URL. `CURSOR_SECRET` is
generated automatically by the Blueprint; for manual setup, create a long random
value. The service health check is `/health`.

Render builds the root `Dockerfile`, starts Uvicorn on Render's `PORT`, and
serves both the API and UI from one free web service.

### 3. Seed 200,000 products

After the first successful deploy, open the Render service's **Shell** and run:

```bash
python -m scripts.seed --count 200000 --clear
```

This performs one set-based PostgreSQL insert rather than 200,000 round trips.
Then open the service's `onrender.com` URL to view the catalogue.

Keep database credentials only in Render environment variables. Never commit
the Supabase connection URL or `.env`.

## What I would improve with more time

- Add migration management with Alembic instead of creating tables at startup.
- Add endpoint-level load tests and publish `EXPLAIN ANALYZE` results.
- Add rate limiting and structured request logging.
- Use product versioning if category changes must preserve historical browsing
  snapshots.

## AI usage note

AI helped me challenge the pagination consistency requirements, review edge
cases, and speed up boilerplate and test creation. I verified the core design:
offset pagination was inappropriate, a non-unique timestamp needed an ID
tie-breaker, inserts needed a fixed snapshot boundary, and mutable category
membership required an explicit product invariant or a versioned data model.
