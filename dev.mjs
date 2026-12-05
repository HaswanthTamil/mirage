#!/usr/bin/env node
/**
 * Start the FastAPI backend and the Next.js frontend together.
 *
 * Usage:
 *   ./dev.mjs
 *   BACKEND_PORT=8001 FRONTEND_PORT=3001 ./dev.mjs
 *   NEXT_PUBLIC_USE_MOCK_API=true ./dev.mjs   # frontend without the backend
 *
 * The frontend is pointed at the backend by default. Environment variables you
 * set before running the script are preserved.
 */

import { spawn, spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const rootDir = dirname(fileURLToPath(import.meta.url));
const backendDir = join(rootDir, "backend");
const frontendDir = join(rootDir, "frontend");

const backendPort = process.env.BACKEND_PORT || "8000";
const frontendPort = process.env.FRONTEND_PORT || "3000";
const apiBaseUrl =
  process.env.NEXT_PUBLIC_API_BASE_URL ||
  `http://localhost:${backendPort}/api/v1`;
const useMockApi = process.env.NEXT_PUBLIC_USE_MOCK_API || "false";
const isWindows = process.platform === "win32";
const npmCommand = isWindows ? "npm.cmd" : "npm";

const useColor = Boolean(process.stdout.isTTY) && !process.env.NO_COLOR;
const color = (code, text) =>
  useColor ? `\x1b[${code}m${text}\x1b[0m` : text;
const labels = {
  dev: color("32", "[dev]"),
  backend: color("36", "[backend]"),
  frontend: color("35", "[frontend]"),
};

const log = (message) => console.log(`${labels.dev} ${message}`);

function fail(message, hint) {
  console.error(`${labels.dev} ${color("31", message)}`);
  if (hint) console.error(`${labels.dev} ${hint}`);
  process.exit(1);
}

function findPython() {
  if (process.env.PYTHON) return process.env.PYTHON;
  const candidates = [
    join(backendDir, ".venv", "bin", "python"),
    join(backendDir, ".venv", "Scripts", "python.exe"),
  ];
  return candidates.find(existsSync) || (isWindows ? "python" : "python3");
}

function runningNextServer() {
  // Next 16 allows one dev server per project directory. Its lock file records
  // the owning process, so we can fail fast instead of spawning a server that
  // will immediately exit.
  const lockPath = join(frontendDir, ".next", "dev", "lock");
  if (!existsSync(lockPath)) return null;
  try {
    const lock = JSON.parse(readFileSync(lockPath, "utf8"));
    if (!lock.pid) return null;
    process.kill(lock.pid, 0); // Signal 0 only checks that the PID is alive.
    return lock;
  } catch {
    return null; // Missing, stale, or unreadable lock: let Next handle it.
  }
}

function checkPrerequisites() {
  if (!existsSync(join(frontendDir, "package.json"))) {
    fail(`Could not find ${join(frontendDir, "package.json")}.`);
  }
  if (!existsSync(join(frontendDir, "node_modules"))) {
    fail(
      "Frontend dependencies are not installed.",
      "Run: npm install --prefix frontend",
    );
  }

  const existing = runningNextServer();
  if (existing) {
    const where = existing.appUrl || `port ${existing.port}`;
    fail(
      `A Next.js dev server is already running for frontend/ ` +
        `(PID ${existing.pid}, ${where}).`,
      `Stop it first (kill ${existing.pid}), then re-run this script.`,
    );
  }

  const python = findPython();
  const probe = spawnSync(python, ["-c", "import fastapi, uvicorn"], {
    cwd: backendDir,
    stdio: "ignore",
  });
  if (probe.error || probe.status !== 0) {
    fail(
      `Backend dependencies are not available with "${python}".`,
      "Run: python3 -m venv backend/.venv && " +
        "backend/.venv/bin/pip install -r backend/requirements.txt",
    );
  }
  return python;
}

const children = [];
let shuttingDown = false;

function pipeLines(stream, prefix, target) {
  let buffer = "";
  stream.setEncoding("utf8");
  stream.on("data", (chunk) => {
    buffer += chunk;
    const lines = buffer.split(/\r?\n/);
    buffer = lines.pop() ?? "";
    for (const line of lines) target.write(`${prefix} ${line}\n`);
  });
  stream.on("end", () => {
    if (buffer) target.write(`${prefix} ${buffer}\n`);
  });
}

function signalChild(child, signal) {
  if (!child || child.exitCode !== null || child.signalCode !== null) return;
  if (isWindows) {
    spawnSync("taskkill", ["/pid", String(child.pid), "/T", "/F"], {
      stdio: "ignore",
    });
    return;
  }
  try {
    // Negative PID targets the whole process group, so child servers (such as
    // the Next.js worker processes) are not left behind.
    process.kill(-child.pid, signal);
  } catch {
    try {
      child.kill(signal);
    } catch {
      // Already gone.
    }
  }
}

function shutdown(exitCode = 0) {
  if (shuttingDown) return;
  shuttingDown = true;
  log("Shutting down dev servers…");

  const alive = children.filter(({ child }) => child.exitCode === null);
  if (alive.length === 0) {
    process.exit(exitCode);
  }

  let remaining = alive.length;
  const finish = () => {
    remaining -= 1;
    if (remaining <= 0) process.exit(exitCode);
  };
  for (const { child } of alive) {
    child.once("exit", finish);
    signalChild(child, "SIGTERM");
  }

  const forceTimer = setTimeout(() => {
    for (const { child } of alive) signalChild(child, "SIGKILL");
    process.exit(exitCode);
  }, 5_000);
  forceTimer.unref();
}

function start(name, command, args, options) {
  log(`Starting ${name}…`);
  const child = spawn(command, args, {
    cwd: options.cwd,
    env: { ...process.env, ...options.env },
    stdio: ["ignore", "pipe", "pipe"],
    detached: !isWindows,
  });

  const prefix = labels[name];
  pipeLines(child.stdout, prefix, process.stdout);
  pipeLines(child.stderr, prefix, process.stderr);

  child.on("error", (error) => {
    console.error(`${prefix} failed to start: ${error.message}`);
    shutdown(1);
  });
  child.on("exit", (code, signal) => {
    if (shuttingDown) return;
    log(
      `${name} exited (${signal ? `signal ${signal}` : `code ${code}`}).`,
    );
    shutdown(code ?? 1);
  });

  children.push({ name, child });
  return child;
}

const python = checkPrerequisites();

for (const signal of ["SIGINT", "SIGTERM", "SIGHUP"]) {
  process.on(signal, () => shutdown(0));
}

log(`Backend:  ${color("4", `http://localhost:${backendPort}`)}`);
log(`Frontend: ${color("4", `http://localhost:${frontendPort}`)}`);
log(`API base: ${apiBaseUrl} (mock adapter: ${useMockApi})`);
log("Press Ctrl+C to stop both servers.");

start(
  "backend",
  python,
  [
    "-m",
    "uvicorn",
    "app.main:app",
    "--reload",
    "--host",
    "127.0.0.1",
    "--port",
    backendPort,
  ],
  {
    cwd: backendDir,
    env: {
      VISBENCH_CORS_ORIGINS:
        process.env.VISBENCH_CORS_ORIGINS ||
        `http://localhost:${frontendPort},http://127.0.0.1:${frontendPort}`,
    },
  },
);

start(
  "frontend",
  npmCommand,
  ["run", "dev", "--", "--port", frontendPort],
  {
    cwd: frontendDir,
    env: {
      NEXT_PUBLIC_API_BASE_URL: apiBaseUrl,
      NEXT_PUBLIC_USE_MOCK_API: useMockApi,
    },
  },
);
