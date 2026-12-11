# DeployPilot

An operations dashboard for stepping through an AI deployment. Queue a workload with a compute profile and a GPU quota. Each reconciliation call creates the next simulated resource and persists an event. The deployment tracks namespace, GPU quota, network policy, and readiness.

Try advancing `vision-training` once to create its network policy. Set simulated health to blocked, then advance again to see the readiness check fail. Clear the health flag and retry. Repeating reconciliation after readiness returns success without creating more resources.

Open [the captured dashboard](docs/run-preview.html) locally to view the dashboard with state recorded from an executed demo workflow. The preview is read-only.

![Live dashboard after a demo action](docs/dashboard.png)

## Run locally

Use Python 3.10 or newer. The dashboard uses HTML, CSS, and JavaScript. Python and SQLite handle the API and persistence. A fresh database loads sample data automatically.

```sh
python3 app.py --port 8080
```

Open [localhost:8080](http://127.0.0.1:8080). Use `--db path/to/demo.sqlite3` to run with a separate database.

## Data sources

The demo uses synthetic deployment records seeded into SQLite on first run. The sample deployments and reconciliation stages are defined in [`core.py`](core.py). Resource and event records are generated as reconciliation advances. No external datasets are required.

## Architecture

```mermaid
flowchart LR
  UI["Deployment dashboard"] --> API["Local JSON API"]
  API --> Controller["Reconciliation and health gate"]
  Controller --> DB[("Deployments, resources, events")]
```

Reconciliation is manually advanced and writes a local resource model. Kubernetes, Terraform, and physical infrastructure remain outside the sandbox.

## How it works

Each reconciliation call advances a deployment through namespace creation, GPU quota, network policy, and readiness. The API records each completed step in SQLite. If the final health check fails, the deployment stays at the network policy stage so you can clear the failure and retry. A retry after readiness leaves the existing resources in place.

## Test and benchmark

```sh
python3 -m unittest -v
python3 benchmark.py --requests 500 --workers 8
python3 benchmark.py --transport http --requests 500 --workers 8
```

The benchmark starts with a fresh temporary database and runs ten warmup iterations. An iteration measures this workload: queue a deployment and reconcile through four stages (five http requests per iteration). The default transport feeds HTTP bytes into the same handler the server uses. Choose `--transport http` to include loopback socket and server-thread overhead.

The recorded run completed 500 iterations with 8 workers at 741.2 iterations/s and 27.354 ms p95. See [the raw run](docs/benchmark.json) for environment and status counts. These results cover the local simulation and depend on the machine and transport.
