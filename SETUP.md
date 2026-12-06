# VisBench Local Setup

Step-by-step setup for a fresh Linux, WSL2, or macOS machine. For the
architecture and API reference, see `README.md` and `backend/README.md`.

## What you need

| Goal | Requirements |
| --- | --- |
| Backend only / test suite | Python 3.11+, `python3-venv` |
| Frontend with mock data | Node.js 20.9+ |
| Full live demo | All of the above, plus Ollama and one vision model |

Versions: `next@16.5.0` requires Node **>= 20.9.0**. The backend requires
Python **3.11+**.

---

## 1. System packages

Ubuntu 24.04 / WSL2 (fixes `ensurepip is not available` when creating a venv):

```bash
sudo apt update
sudo apt install -y python3.12-venv
```

macOS: install Python 3.11+ from python.org or Homebrew (`brew install python`).

## 2. Node.js 20.9+

Check your version first:

```bash
node -v
```

If it is below 20.9, upgrade with nvm:

```bash
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash
source ~/.bashrc
nvm install --lts
nvm use --lts
node -v   # 22.x or 24.x
```

Do not use the older distro `nodejs` package.

## 3. Backend dependencies

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
```

At this point the test suite runs without Ollama:

```bash
cd ..              # repo root
backend/scripts/test.sh
# or: cd backend && .venv/bin/pytest
```

## 4. Frontend dependencies

```bash
# from the repo root
npm install --prefix frontend
```

> **WSL tip:** if the repo is on `/mnt/c` or `/mnt/d`, Node installs and the
> Next.js file watcher are slow. For a snappier dev server, copy the repo to
> the Linux filesystem (e.g. `~/Mirage`) and work there.

## 5. Ollama (only for real model evaluation)

Engine 1 (challenge generation) works without Ollama. Engine 2 needs a running
instance at `http://localhost:11434`.

Linux / WSL2:

```bash
curl -fsSL https://ollama.com/install.sh | sh
sudo systemctl enable --now ollama
curl http://localhost:11434/api/version
```

macOS / Windows: install the Ollama app from <https://ollama.com/download>.

Pull at least one model:

```bash
ollama pull moondream:1.8b          # smallest; good first test
ollama pull qwen3-vl:2b             # full demo catalog
ollama pull granite3.2-vision:2b    # full demo catalog
```

CPU-only machines will be slow; start with one model and expect minutes per
run. On multicore CPUs, copy `backend/.env.example` to `backend/.env` and try
`VISBENCH_NUM_THREADS=8` (or your core count) so Ollama uses more threads.

If Ollama runs on Windows instead of inside WSL, confirm WSL can reach it:

```bash
curl http://localhost:11434/api/version
```

## 6. Start the app

```bash
# from the repo root
./dev.mjs
```

`dev.mjs` starts both servers and points the frontend at the backend, so no
`.env.local` is needed.

- Frontend: <http://localhost:3000>
- Backend: <http://localhost:8000> (API docs at `/docs`)
- Health: <http://localhost:8000/api/v1/health>

Optional overrides:

```bash
BACKEND_PORT=8001 FRONTEND_PORT=3001 ./dev.mjs
NEXT_PUBLIC_USE_MOCK_API=true ./dev.mjs   # frontend without the backend
```

`dev.mjs` exits early if `frontend/node_modules` is missing, and falls back to
system `python3` if `backend/.venv` does not exist. Complete steps 3 and 4
first.

### Database location on WSL

SQLite runs in WAL mode, and WAL locking is unreliable on the Windows DrvFs/9p
mounts (`/mnt/c`, `/mnt/d`). Under concurrent reads and writes this can surface
as `sqlite3.OperationalError: disk I/O error`, which the browser then shows as
an opaque `NetworkError`. Keep the database on the Linux filesystem by adding
this to `backend/.env`:

```bash
mkdir -p ~/.local/share/visbench
# backend/.env
VISBENCH_DB_PATH=~/.local/share/visbench/evaluations.db
```

To carry over an existing database, stop the backend and copy it (or use
`sqlite3 old.db ".backup new.db"` if the WAL file is non-empty). On startup the
backend also resolves runs left `queued`/`running` by a crashed or restarted
process, so they no longer appear to be in progress forever.

## 7. Run the checks

```bash
backend/scripts/test.sh          # backend suite (no Ollama needed)
npm --prefix frontend run lint
npm --prefix frontend run build
```

## Troubleshooting

- **`ensurepip is not available`** — install `python3.12-venv` (step 1).
- **`next` fails with an unsupported Node version** — upgrade Node to 20.9+
  (step 2).
- **Port already in use** — free `3000`, `8000`, or `11434`, or use the
  `BACKEND_PORT` / `FRONTEND_PORT` overrides.
- **Frontend shows no models / engine offline** — confirm Ollama is running
  and the model tags exactly match the catalog (`qwen3-vl:2b`,
  `moondream:1.8b`, `granite3.2-vision:2b`).
- **Next.js won't start** — only one dev server is allowed per project
  directory; stop any existing `npm run dev` for `frontend/`.
- **Slow installs or dev server on WSL** — move the repo off `/mnt/*`.
- **Browser shows `NetworkError` / `Failed to fetch`** — check the backend log
  for `disk I/O error`. Moving the SQLite database off `/mnt/*` (see
  "Database location on WSL") fixes the usual cause.
