"""
database.py — SQLite database layer with async support.

Tables:
  - api_keys: Stores encrypted API keys with provider info and status
  - usage_logs: Tracks token usage per request for monitoring

All API keys are encrypted before storage (see encryption.py).
"""

import os
import aiosqlite
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from encryption import encrypt_api_key, decrypt_api_key, mask_api_key

# On Vercel, the project dir is read-only — use /tmp/ for SQLite.
# In containers/Kubernetes, allow overriding via DB_PATH (e.g. /app/data/nexus_hub.db).
if os.environ.get("DB_PATH"):
    DB_PATH = Path(os.environ["DB_PATH"])
elif os.environ.get("VERCEL"):
    DB_PATH = Path("/tmp/nexus_hub.db")
else:
    DB_PATH = Path(__file__).parent / "nexus_hub.db"


async def init_db():
    """
    Initialize the database schema.
    Called once on application startup.
    """
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        # API Keys table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS api_keys (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                provider TEXT NOT NULL,
                label TEXT NOT NULL,
                key_encrypted TEXT NOT NULL,
                key_masked TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                status_message TEXT DEFAULT '',
                models_json TEXT DEFAULT '[]',
                rate_limits_json TEXT DEFAULT '{}',
                last_validated TEXT,
                created_at TEXT NOT NULL
            )
        """)
        
        # Usage Logs table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS usage_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key_id INTEGER,
                provider TEXT NOT NULL,
                model TEXT NOT NULL,
                prompt_tokens INTEGER DEFAULT 0,
                completion_tokens INTEGER DEFAULT 0,
                total_tokens INTEGER DEFAULT 0,
                latency_ms REAL DEFAULT 0,
                status TEXT DEFAULT 'success',
                timestamp TEXT NOT NULL,
                FOREIGN KEY (key_id) REFERENCES api_keys(id) ON DELETE CASCADE
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS assistant_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key_id INTEGER NOT NULL,
                provider TEXT NOT NULL,
                model TEXT NOT NULL,
                prompt TEXT NOT NULL,
                status TEXT NOT NULL,
                agent_results_json TEXT NOT NULL,
                assistant_response TEXT NOT NULL DEFAULT '',
                total_tokens INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
        """)
        
        # Index for faster queries
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_usage_timestamp 
            ON usage_logs(timestamp DESC)
        """)
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_usage_provider 
            ON usage_logs(provider)
        """)
        
        await db.commit()
        print(f"[Database] Initialized at {DB_PATH}")


async def check_db_health() -> bool:
    """Verify the SQLite database is reachable and responds to a simple query."""
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT 1") as cursor:
                await cursor.fetchone()
        return True
    except Exception:
        return False


# ─── API Keys CRUD ────────────────────────────────────────────────────────────

async def add_api_key(provider: str, label: str, raw_key: str) -> dict:
    """
    Add a new API key to the database.
    The key is encrypted before storage.
    
    Returns:
        dict: The created key record (with masked key, never the real key)
    """
    encrypted = encrypt_api_key(raw_key)
    masked = mask_api_key(raw_key)
    now = datetime.now(timezone.utc).isoformat()
    
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """INSERT INTO api_keys 
               (provider, label, key_encrypted, key_masked, status, created_at)
               VALUES (?, ?, ?, ?, 'pending', ?)""",
            (provider, label, encrypted, masked, now)
        )
        await db.commit()
        key_id = cursor.lastrowid
    
    return {
        "id": key_id,
        "provider": provider,
        "label": label,
        "key_masked": masked,
        "status": "pending",
        "status_message": "",
        "models": [],
        "rate_limits": {},
        "last_validated": None,
        "created_at": now
    }


async def get_all_keys() -> list[dict]:
    """
    Retrieve all API keys (masked, never decrypted).
    
    Returns:
        list[dict]: All stored keys with their status and metadata
    """
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """SELECT id, provider, label, key_masked, status, status_message,
                      models_json, rate_limits_json, last_validated, created_at
               FROM api_keys ORDER BY created_at DESC"""
        )
        rows = await cursor.fetchall()
    
    return [
        {
            "id": row["id"],
            "provider": row["provider"],
            "label": row["label"],
            "key_masked": row["key_masked"],
            "status": row["status"],
            "status_message": row["status_message"],
            "models": json.loads(row["models_json"]) if row["models_json"] else [],
            "rate_limits": json.loads(row["rate_limits_json"]) if row["rate_limits_json"] else {},
            "last_validated": row["last_validated"],
            "created_at": row["created_at"]
        }
        for row in rows
    ]


async def get_key_by_id(key_id: int) -> Optional[dict]:
    """Retrieve a single key by ID (masked)."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """SELECT id, provider, label, key_masked, status, status_message,
                      models_json, rate_limits_json, last_validated, created_at
               FROM api_keys WHERE id = ?""",
            (key_id,)
        )
        row = await cursor.fetchone()
    
    if not row:
        return None
    
    return {
        "id": row["id"],
        "provider": row["provider"],
        "label": row["label"],
        "key_masked": row["key_masked"],
        "status": row["status"],
        "status_message": row["status_message"],
        "models": json.loads(row["models_json"]) if row["models_json"] else [],
        "rate_limits": json.loads(row["rate_limits_json"]) if row["rate_limits_json"] else {},
        "last_validated": row["last_validated"],
        "created_at": row["created_at"]
    }


async def get_decrypted_key(key_id: int) -> Optional[str]:
    """
    Retrieve and DECRYPT an API key for making API calls.
    ⚠️  This returns the raw key — never log or expose it!
    """
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT key_encrypted FROM api_keys WHERE id = ?", (key_id,)
        )
        row = await cursor.fetchone()
    
    if not row:
        return None
    
    return decrypt_api_key(row[0])


async def update_key_status(
    key_id: int,
    status: str,
    status_message: str = "",
    models: list = None,
    rate_limits: dict = None
):
    """Update the validation status of a key."""
    now = datetime.now(timezone.utc).isoformat()
    
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """UPDATE api_keys 
               SET status = ?, status_message = ?, 
                   models_json = ?, rate_limits_json = ?,
                   last_validated = ?
               WHERE id = ?""",
            (
                status,
                status_message,
                json.dumps(models or []),
                json.dumps(rate_limits or {}),
                now,
                key_id
            )
        )
        await db.commit()


async def delete_api_key(key_id: int) -> bool:
    """Delete an API key and its associated usage logs."""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("DELETE FROM api_keys WHERE id = ?", (key_id,))
        await db.commit()
        return cursor.rowcount > 0


# ─── Usage Logs ───────────────────────────────────────────────────────────────

async def log_usage(
    key_id: int,
    provider: str,
    model: str,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    total_tokens: int = 0,
    latency_ms: float = 0,
    status: str = "success"
):
    """Log a usage event (API call with token counts)."""
    now = datetime.now(timezone.utc).isoformat()
    
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """INSERT INTO usage_logs 
               (key_id, provider, model, prompt_tokens, completion_tokens,
                total_tokens, latency_ms, status, timestamp)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (key_id, provider, model, prompt_tokens, completion_tokens,
             total_tokens, latency_ms, status, now)
        )
        await db.commit()


async def get_usage_logs(limit: int = 50, provider: str = None) -> list[dict]:
    """Retrieve recent usage logs, optionally filtered by provider."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        
        if provider:
            cursor = await db.execute(
                """SELECT ul.*, ak.label as key_label 
                   FROM usage_logs ul 
                   LEFT JOIN api_keys ak ON ul.key_id = ak.id
                   WHERE ul.provider = ?
                   ORDER BY ul.timestamp DESC LIMIT ?""",
                (provider, limit)
            )
        else:
            cursor = await db.execute(
                """SELECT ul.*, ak.label as key_label 
                   FROM usage_logs ul 
                   LEFT JOIN api_keys ak ON ul.key_id = ak.id
                   ORDER BY ul.timestamp DESC LIMIT ?""",
                (limit,)
            )
        
        rows = await cursor.fetchall()
    
    return [
        {
            "id": row["id"],
            "key_id": row["key_id"],
            "key_label": row["key_label"],
            "provider": row["provider"],
            "model": row["model"],
            "prompt_tokens": row["prompt_tokens"],
            "completion_tokens": row["completion_tokens"],
            "total_tokens": row["total_tokens"],
            "latency_ms": round(row["latency_ms"], 1),
            "status": row["status"],
            "timestamp": row["timestamp"]
        }
        for row in rows
    ]


async def get_dashboard_stats() -> dict:
    """
    Aggregate statistics for the dashboard overview.
    
    Returns:
        dict with total_keys, valid_keys, invalid_keys, total_models,
        total_requests, total_tokens, providers breakdown
    """
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        
        # Key stats
        cursor = await db.execute("SELECT COUNT(*) as cnt FROM api_keys")
        total_keys = (await cursor.fetchone())["cnt"]
        
        cursor = await db.execute(
            "SELECT COUNT(*) as cnt FROM api_keys WHERE status = 'valid'"
        )
        valid_keys = (await cursor.fetchone())["cnt"]
        
        cursor = await db.execute(
            "SELECT COUNT(*) as cnt FROM api_keys WHERE status = 'invalid'"
        )
        invalid_keys = (await cursor.fetchone())["cnt"]
        
        # Models count (from all valid keys)
        cursor = await db.execute(
            "SELECT models_json FROM api_keys WHERE status = 'valid'"
        )
        rows = await cursor.fetchall()
        all_models = set()
        for row in rows:
            models = json.loads(row["models_json"]) if row["models_json"] else []
            all_models.update(models)
        
        # Usage stats
        cursor = await db.execute(
            """SELECT COUNT(*) as total_requests, 
                      COALESCE(SUM(total_tokens), 0) as total_tokens
               FROM usage_logs"""
        )
        usage_row = await cursor.fetchone()
        
        # Per-provider breakdown
        cursor = await db.execute(
            """SELECT provider, COUNT(*) as key_count,
                      SUM(CASE WHEN status = 'valid' THEN 1 ELSE 0 END) as valid_count
               FROM api_keys GROUP BY provider"""
        )
        provider_rows = await cursor.fetchall()
        providers = {
            row["provider"]: {
                "total_keys": row["key_count"],
                "valid_keys": row["valid_count"]
            }
            for row in provider_rows
        }
    
    return {
        "total_keys": total_keys,
        "valid_keys": valid_keys,
        "invalid_keys": invalid_keys,
        "pending_keys": total_keys - valid_keys - invalid_keys,
        "total_models": len(all_models),
        "total_requests": usage_row["total_requests"],
        "total_tokens": usage_row["total_tokens"],
        "providers": providers
    }


async def save_assistant_run(
    key_id: int,
    provider: str,
    model: str,
    prompt: str,
    status: str,
    agent_results: list[dict],
    assistant_response: str,
    total_tokens: int,
) -> dict:
    """Persist an assistant run and its sub-agent results."""
    created_at = datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """INSERT INTO assistant_runs
               (key_id, provider, model, prompt, status, agent_results_json,
                assistant_response, total_tokens, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                key_id,
                provider,
                model,
                prompt,
                status,
                json.dumps(agent_results),
                assistant_response,
                total_tokens,
                created_at,
            ),
        )
        await db.commit()

    return {
        "id": cursor.lastrowid,
        "key_id": key_id,
        "provider": provider,
        "model": model,
        "prompt": prompt,
        "status": status,
        "agent_results": agent_results,
        "assistant_response": assistant_response,
        "total_tokens": total_tokens,
        "created_at": created_at,
    }


async def get_assistant_runs(limit: int = 10) -> list[dict]:
    """Return recent assistant runs, newest first."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """SELECT id, key_id, provider, model, prompt, status,
                      agent_results_json, assistant_response, total_tokens, created_at
               FROM assistant_runs
               ORDER BY created_at DESC, id DESC
               LIMIT ?""",
            (limit,),
        )
        rows = await cursor.fetchall()

    return [
        {
            "id": row["id"],
            "key_id": row["key_id"],
            "provider": row["provider"],
            "model": row["model"],
            "prompt": row["prompt"],
            "status": row["status"],
            "agent_results": json.loads(row["agent_results_json"]),
            "assistant_response": row["assistant_response"],
            "total_tokens": row["total_tokens"],
            "created_at": row["created_at"],
        }
        for row in rows
    ]
