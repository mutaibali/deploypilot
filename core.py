"""Persisted deployment reconciliation against a local resource model."""
import re

TITLE = "DeployPilot"
STAGES = (("Queued", "Namespace"), ("Namespace", "GPU quota"),
          ("GPU quota", "Network policy"), ("Network policy", "Ready"))


def setup(db):
    db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS deployments (
            name TEXT PRIMARY KEY, gpus INTEGER NOT NULL CHECK(gpus BETWEEN 1 AND 64),
            profile TEXT NOT NULL, stage INTEGER NOT NULL DEFAULT 0, blocked INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS resources (
            deployment TEXT REFERENCES deployments(name), kind TEXT, PRIMARY KEY(deployment,kind));
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY, deployment TEXT REFERENCES deployments(name),
            message TEXT, timestamp TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY);
    """)
    if db.execute("INSERT OR IGNORE INTO metadata VALUES ('seeded')").rowcount:
        db.executemany("INSERT INTO deployments VALUES (?, ?, ?, 0, 0)",
                       [("inference-west", 8, "Virtual machine"), ("vision-training", 16, "Bare metal"),
                        ("nightly-embeddings", 2, "Virtual machine")])
        for name, steps in [("inference-west", 4), ("vision-training", 2)]:
            for _ in range(steps):
                reconcile(db, name)


def reconcile(db, name):
    row = db.execute("SELECT * FROM deployments WHERE name=?", (name,)).fetchone()
    if row is None:
        return 404, {"error": "Deployment not found"}
    stage = row["stage"]
    if stage == len(STAGES):
        return 200, {"message": "Deployment already ready"}
    _, next_stage = STAGES[stage]
    if next_stage == "Ready" and row["blocked"]:
        db.execute("INSERT INTO events(deployment,message) VALUES (?,?)", (name, "Health check failed"))
        return 409, {"error": "Health check failed. Clear the failure and reconcile again."}
    if next_stage != "Ready":
        db.execute("INSERT OR IGNORE INTO resources VALUES (?,?)", (name, next_stage))
    db.execute("UPDATE deployments SET stage=stage+1 WHERE name=?", (name,))
    db.execute("INSERT INTO events(deployment,message) VALUES (?,?)", (name, next_stage))
    return 200, {"message": f"{name} · {next_stage}"}


def snapshot(db):
    rows = db.execute("SELECT * FROM deployments ORDER BY name").fetchall()
    ready = sum(row["stage"] == len(STAGES) for row in rows)
    events = db.execute("SELECT timestamp,deployment,message FROM events ORDER BY id DESC LIMIT 12")
    return {"metrics": [["Deployments", len(rows)], ["Ready", ready],
                        ["In progress", len(rows)-ready], ["Requested GPUs", sum(r["gpus"] for r in rows)]],
            "tables": [
                {"title": "Deployment queue", "headers": ["Deployment", "Compute", "GPUs", "Last completed step", "Health"],
                 "rows": [[r["name"], r["profile"], r["gpus"],
                           STAGES[r["stage"]-1][1] if r["stage"] else "Queued",
                           "Blocked" if r["blocked"] else "Clear"] for r in rows]},
                {"title": "Reconciliation events", "headers": ["UTC", "Deployment", "Event"],
                 "rows": [list(row) for row in events]}]}


def change(db, data):
    name = data.get("name", "")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9-]{1,39}", name):
        return 400, {"error": "Enter a lowercase deployment slug"}
    action = data.get("action")
    if action == "reconcile":
        return reconcile(db, name)
    if action == "health":
        blocked = data.get("blocked") == "yes"
        result = db.execute("UPDATE deployments SET blocked=? WHERE name=? AND stage<?",
                            (blocked, name, len(STAGES)))
        if result.rowcount:
            return 200, {"message": "Health updated"}
        return 404, {"error": "Pending deployment not found"}
    if action != "deploy":
        return 400, {"error": "Unknown action"}
    gpus = int(data.get("gpus", 0))
    profile = data.get("profile")
    if not 1 <= gpus <= 64 or profile not in ("Bare metal", "Virtual machine"):
        return 400, {"error": "Choose a compute profile and 1–64 GPUs"}
    db.execute("INSERT INTO deployments(name,gpus,profile) VALUES (?,?,?)", (name,gpus,profile))
    db.execute("INSERT INTO events(deployment,message) VALUES (?,?)", (name,"Queued"))
    return 201, {"message": f"Queued {name}"}
