import os
from typing import Optional
import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")


def normalize_pair(person_a: str, person_b: str) -> tuple[str, str]:
    """Sort and lowercase names so (A, B) and (B, A) share the same cache entry."""
    a, b = sorted([person_a.strip().lower(), person_b.strip().lower()])
    return a, b


def get_conn():
    if not DATABASE_URL:
        raise ValueError("DATABASE_URL is not set. Add it to your .env file.")
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def init_db() -> None:
    """Create caching tables if they don't exist."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS connections (
                    id SERIAL PRIMARY KEY,
                    person_a VARCHAR(255) NOT NULL,
                    person_b VARCHAR(255) NOT NULL,
                    relation_type VARCHAR(50) NOT NULL,
                    context VARCHAR(255),
                    proof TEXT NOT NULL,
                    source_link TEXT,
                    confidence FLOAT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE (person_a, person_b, relation_type)
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS failed_checks (
                    id SERIAL PRIMARY KEY,
                    person_a VARCHAR(255) NOT NULL,
                    person_b VARCHAR(255) NOT NULL,
                    relation_type VARCHAR(50) NOT NULL,
                    proof TEXT NOT NULL,
                    confidence FLOAT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE (person_a, person_b, relation_type)
                );
            """)
        conn.commit()


def check_cache(person_a: str, person_b: str, relation_type: str) -> Optional[dict]:
    """Return cached verdict dict if present in connections or failed_checks, else None."""
    a, b = normalize_pair(person_a, person_b)
    r_type = relation_type.strip().upper()

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT relation_type, context, proof, source_link, confidence
                FROM connections
                WHERE person_a = %s AND person_b = %s AND relation_type = %s
                """,
                (a, b, r_type),
            )
            row = cur.fetchone()
            if row:
                return {"valid": True, **row, "source": "cache"}

            cur.execute(
                """
                SELECT relation_type, proof, confidence
                FROM failed_checks
                WHERE person_a = %s AND person_b = %s AND relation_type = %s
                """,
                (a, b, r_type),
            )
            row = cur.fetchone()
            if row:
                return {
                    "valid": False,
                    **row,
                    "context": None,
                    "source_link": None,
                    "source": "cache",
                }
    return None


def save_verdict(person_a: str, person_b: str, verdict: dict) -> None:
    """Save a fresh Tier 1 verdict into connections or failed_checks."""
    a, b = normalize_pair(person_a, person_b)
    r_type = verdict["relation_type"].strip().upper()

    with get_conn() as conn:
        with conn.cursor() as cur:
            if verdict["valid"]:
                cur.execute(
                    """
                    INSERT INTO connections (person_a, person_b, relation_type, context, proof, source_link, confidence)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (person_a, person_b, relation_type) DO NOTHING
                    """,
                    (
                        a,
                        b,
                        r_type,
                        verdict.get("context"),
                        verdict["proof"],
                        verdict.get("source_link"),
                        verdict["confidence"],
                    ),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO failed_checks (person_a, person_b, relation_type, proof, confidence)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (person_a, person_b, relation_type) DO NOTHING
                    """,
                    (
                        a,
                        b,
                        r_type,
                        verdict["proof"],
                        verdict["confidence"],
                    ),
                )
        conn.commit()