# QFA-LTL Console API v1

Backend endpoints that turn the Verification Console into a product: verdict
explanations, run history, exports, curated demo scenarios and pasted OpenQASM
circuits. They live in `webapp/product_api.py` and are mounted by
`webapp/app.py`. The existing `POST /api/verify` and `POST /api/run` are
unchanged.

Everything runs on the local Aer simulator with IBM fake-backend noise
models (`fake_brisbane`, `fake_sherbrooke`). No hardware credentials are
accepted.

## Quick start

```bash
docker compose up            # http://localhost:8001, history kept in a volume
# or, without Docker
pip install -r requirements-dev.txt
python -m uvicorn webapp.app:app --port 8001
```

Interactive API docs: `http://localhost:8001/docs`.

## Drop-in for the current console

`POST /api/v1/runs` returns every field `POST /api/verify` returns (`circuit`,
`circuit_name`, `num_qubits`, `backend`, `spec`, `metric`, `target`,
`adversarial_noise`, `verdict`, `metric_value`, `threshold`,
`calibration_loss`, `counts`) and accepts the same request body. The console
already reads its endpoint from the URL, so this works today with no UI change:

```
http://localhost:8001/?api=/api/v1/runs
```

Every run made that way is saved to history and gets an `id` and an
`explanation`.

## Endpoints

| Method | Path | What it does |
|---|---|---|
| GET | `/api/v1/health` | Status, Qiskit versions, number of stored runs |
| GET | `/api/v1/catalog` | Presets, demo scenarios, backends, metrics, limits, spec grammar |
| POST | `/api/v1/circuits/inspect` | Validate pasted QASM, return gate counts, ideal top outcomes and a suggested spec |
| POST | `/api/v1/runs` | Run a verification and save it |
| GET | `/api/v1/runs?limit=&offset=&verdict=&circuit=` | History, newest first (summary rows) |
| GET | `/api/v1/runs/{id}` | One full run |
| GET | `/api/v1/runs/{id}/export?format=md\|json\|csv` | Download one run |
| GET | `/api/v1/runs/export.csv` | Download all runs as CSV |
| DELETE | `/api/v1/runs/{id}` | Remove a run |

### `POST /api/v1/runs` body

Exactly one of `scenario`, `qasm` or `circuit` picks what to run.

```jsonc
{
  "scenario": "ghz-bug",          // demo scenario id; fills every other field, seed 7
  "circuit": "ghz",               // or a preset: ghz | bv10 | qpe | stress7
  "qasm": "OPENQASM 2.0; ...",    // or a pasted circuit (≤ 12 qubits, must measure)
  "name": "My circuit",           // display name for pasted circuits
  "spec": "F(prob(|111>) > 0.45)",// optional for presets (preset default), required for qasm
  "metric": "probability",        // probability | parity | expectation
  "target": "",                   // optional override, comma-separated for parity
  "backend": "fake_brisbane",
  "noise": 0.0,                   // injected adversarial gate-error rate, 0–1
  "shots": 1024,                  // 128–16384
  "seed": null,                   // set for a reproducible run
  "label": "Before fix",          // optional note shown in history
  "save": true
}
```

Errors: `400` for an unknown preset, scenario, backend or metric; `422` for
bad QASM, a bad spec or target, or out-of-range numbers. `detail` is a
readable message suitable for showing to the user.

### Response additions beyond `/api/verify`

```jsonc
{
  "id": "1fc332aee8a7", "created_at": "2026-12-03T15:08:31+00:00",
  "shots": 1024, "seed": 7, "label": "...", "scenario": "ghz-bug", "expected_verdict": "fail",
  "anchor_method": "derived",
  "anchor_details": { "p_ideal": 0.45, "survival": 0.740, "effective_volume": 13.7, "margin": 0.029, ... },
  "elapsed_seconds": 4.5,
  "explanation": {
    "headline": "FAIL: the measured probability of the target state |111⟩ was 0.0059, which is not at or above the noise-adjusted anchor of 0.3042.",
    "summary": "The circuit's output missed the noise-adjusted anchor by 20.8 standard errors. The circuit itself does not meet the specification.",
    "steps": [ { "title": "Read the specification", "detail": "..." }, ... ],
    "margin": { "gap": -0.298, "standard_errors": 20.8, "strength": "clear", "shots_to_flip": 306 },
    "flip": "The verdict would flip if the measured value rose by 0.2984, about 306 of 1024 shots.",
    "caveats": [ "Even a perfect, noiseless run of this circuit gives 0.0000, ..." ]
  }
}
```

Standard errors are shot-noise standard errors at the anchor, √(a(1−a)/shots).
`margin.strength` is `clear` (≥ 3 standard errors from the anchor),
`moderate` (1–3) or `marginal` (< 1, a rerun could flip it).

## Demo scenarios

All use seed 7, so they give the same verdict every time.

| id | Story | Verdict |
|---|---|---|
| `bv-clean` | Bernstein–Vazirani under device noise passes | pass |
| `bv-attacked` | Same circuit with 30% injected gate errors is caught | fail |
| `ghz-bug` | GHZ with a missing CNOT is caught | fail |
| `ghz-impossible-spec` | Asking a correct GHZ for 70% on \|111⟩ fails, and the explanation says even a perfect run gives 50% | fail |
| `bell-forbidden` | Upper-bound property `G(prob(\|01>) < 0.05)` on a Bell pair passes | pass |

## Suggested UI wiring (for the console owner)

These are suggestions only; no file under `webapp/static/` was changed.

1. Point `API_BASE` at `/api/v1/runs` (or keep `?api=`).
2. Show `explanation.headline` and `summary` under the verdict, `steps` in a
   collapsible "How we decided", and `caveats` as notes.
3. A "Demo" picker from `catalog.scenarios` that posts `{scenario: id}`.
4. A History tab from `GET /api/v1/runs`, reopening via `GET /api/v1/runs/{id}`.
5. Download buttons linking to `/api/v1/runs/{id}/export?format=md|json`.
6. A "Paste QASM" option that calls `/circuits/inspect` first to show the
   ideal outcomes and `suggested_spec`.
7. GHZ preset: `F(prob(|111>) > 0.7)` in `script.js` is unreachable (ideal
   GHZ gives 0.5). The catalog uses `> 0.45`.

## Storage

Runs are kept in SQLite at `$QFA_DATA_DIR/runs.db` (default `./data/`, which
is git-ignored; `/data` in Docker, on a named volume). Runs are serialized:
one verification at a time, about 4–5 s each on a laptop.
