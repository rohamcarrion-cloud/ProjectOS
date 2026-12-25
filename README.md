# ProjectOS

A local-first personal command center. This first slice is **Today**: a daily focus list stored in SQLite, with tags on every item.

The app runs entirely on localhost. There is no account system and no cloud service.

## What exists now

- Today home view
- Create, edit, complete, and remove focus items
- Add and remove tags on each item
- SQLite persistence

Tasks, Notes, Links, Search, backups, and JSON export/import are not built yet. The schema and folders leave room for them; see [ARCHITECTURE.md](ARCHITECTURE.md).

## Run on localhost

You need Python 3.12+ and Node.js 20+.

### 1. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The API listens at [http://127.0.0.1:8000](http://127.0.0.1:8000). SQLite is created at `backend/data/projectos.db` on first start.

### 2. Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). Vite proxies `/api` to the backend.

## Tests

```bash
cd backend
source .venv/bin/activate
pytest
```

Frontend date helpers, typecheck, and production build:

```bash
cd frontend
npm test
npm run build
```
