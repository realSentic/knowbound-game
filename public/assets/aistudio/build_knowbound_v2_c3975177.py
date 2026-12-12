#!/usr/bin/env python3
"""
KnowBound Project Generator (build_knowbound.py)
================================================
Scaffolds the complete Chapter 1 KnowBound capstone project on disk:
  1. backend/       - Python SQLite database, PDF validation & reading-order
                      extraction, AI Q&A generation (with explicit API key
                      placeholder + offline fallback), content validator,
                      HTTP service, and CLI pipeline.
  2. godot_project/ - Godot 4.6 3D third-person roguelike dungeon game with
                      Main Menu + FileDialog PDF Upload, QuestionDataLoader.gd,
                      and 5 distinct reusable room scenes (Monster Arena,
                      Treasure Chamber, Ancient Trial, Archer's Trial, and
                      Guardian's Chamber Boss Battle).

Usage:
  python3 build_knowbound.py --output ./knowbound
  python3 build_knowbound.py --output ./knowbound --force
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
import textwrap


def write_file(base_dir: Path, rel_path: str, content: str, executable: bool = False) -> Path:
    target = base_dir / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    normalized = textwrap.dedent(content).lstrip("\n")
    target.write_text(normalized, encoding="utf-8")
    if executable:
        try:
            target.chmod(0o755)
        except OSError:
            pass
    return target


# ==============================================================================
# 1. BACKEND FILES (Python + SQLite + PDF Pipeline + AI Placeholder + HTTP/CLI)
# ==============================================================================

BACKEND_ENV_EXAMPLE = r"""
# ============================================================================
# KnowBound Backend Configuration
# ============================================================================
# Paste your real Gemini API key below and save this file as `.env` inside
# `backend/` (i.e. `backend/.env`).
#
# IMPORTANT: Keep `YOUR_AI_API_KEY_HERE` out of version control when replaced.
# While the key remains `YOUR_AI_API_KEY_HERE` (or unset), KnowBound
# automatically runs its deterministic offline question generator so you can
# test the full PDF -> JSON -> Godot 4.6 dungeon pipeline immediately.
# ============================================================================

GEMINI_API_KEY="YOUR_AI_API_KEY_HERE"
GEMINI_MODEL="gemini-2.5-flash"

KNOWBOUND_DB_PATH="data/knowbound.db"
KNOWBOUND_EXPORT_DIR="exports"
KNOWBOUND_GODOT_DATA_PATH="../godot_project/data/questions.json"
KNOWBOUND_HOST="127.0.0.1"
KNOWBOUND_PORT="8000"
"""

BACKEND_REQUIREMENTS = r"""
pypdf>=4.0.0
google-genai>=1.0.0
python-dotenv>=1.0.0
"""

BACKEND_CONFIG_PY = r'''
"""
KnowBound Configuration & Explicit AI API Key Placeholder.

WHERE TO PUT YOUR AI API KEY:
  1. Copy `backend/.env.example` to `backend/.env` and replace
     `YOUR_AI_API_KEY_HERE` with your actual Gemini API key, OR
  2. Export `GEMINI_API_KEY="your-real-key"` in your shell before running
     `python3 server.py`.

Never commit a live API key to Git. While `GEMINI_API_KEY` is empty or equals
`AI_API_KEY_PLACEHOLDER`, `question_generator.py` cleanly falls back to the
deterministic source-grounded offline generator.
"""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# Explicit placeholder checked at runtime:
AI_API_KEY_PLACEHOLDER = "YOUR_AI_API_KEY_HERE"


def _load_dotenv_file(env_path: Path) -> None:
    if not env_path.exists():
        return
    try:
        from dotenv import load_dotenv  # type: ignore
        load_dotenv(dotenv_path=env_path, override=False)
        return
    except ImportError:
        pass

    # Lightweight stdlib .env fallback if python-dotenv is not installed
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv_file(BASE_DIR / ".env")

GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", AI_API_KEY_PLACEHOLDER).strip()
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

DB_PATH: Path = (BASE_DIR / os.getenv("KNOWBOUND_DB_PATH", "data/knowbound.db")).resolve()
EXPORT_DIR: Path = (BASE_DIR / os.getenv("KNOWBOUND_EXPORT_DIR", "exports")).resolve()
GODOT_DATA_PATH: Path = (
    BASE_DIR / os.getenv("KNOWBOUND_GODOT_DATA_PATH", "../godot_project/data/questions.json")
).resolve()

SERVER_HOST: str = os.getenv("KNOWBOUND_HOST", "127.0.0.1")
SERVER_PORT: int = int(os.getenv("KNOWBOUND_PORT", "8000"))

MIN_EXTRACTED_CHARS: int = 80
DEFAULT_QUESTION_COUNT: int = 5
MIN_RELEVANCE_SCORE: float = 0.20


def get_api_key() -> str:
    return os.getenv("GEMINI_API_KEY", GEMINI_API_KEY).strip()


def is_placeholder_key(api_key: str | None = None) -> bool:
    key = (api_key if api_key is not None else get_api_key()).strip()
    return not key or key == AI_API_KEY_PLACEHOLDER or "YOUR_AI_API_KEY" in key
'''

BACKEND_DB_PY = r'''
"""
SQLite Persistence Layer for KnowBound.

Stores:
  - documents: uploaded/processed PDF metadata and extracted reading-order text
  - generation_runs: seed, model/mode, validation counts, and JSON export path
  - questions: generated & validated Q&A items linked to each run
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any

from config import DB_PATH


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    target = Path(db_path or DB_PATH)
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Path | None = None) -> None:
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                sha256 TEXT NOT NULL UNIQUE,
                page_count INTEGER NOT NULL,
                char_count INTEGER NOT NULL,
                extracted_text TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS generation_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL,
                seed INTEGER NOT NULL,
                model_used TEXT NOT NULL,
                mode TEXT NOT NULL,
                requested_count INTEGER NOT NULL,
                validated_count INTEGER NOT NULL,
                rejected_count INTEGER NOT NULL,
                export_path TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                question_index INTEGER NOT NULL,
                q_type TEXT NOT NULL,
                room_type TEXT NOT NULL DEFAULT 'treasure_chamber',
                topic TEXT NOT NULL,
                prompt TEXT NOT NULL,
                choices_json TEXT NOT NULL,
                answer_json TEXT NOT NULL,
                challenge_json TEXT NOT NULL DEFAULT '{}',
                explanation TEXT NOT NULL,
                source_excerpt TEXT NOT NULL,
                relevance_score REAL NOT NULL,
                is_valid INTEGER NOT NULL,
                validation_notes TEXT NOT NULL,
                FOREIGN KEY (run_id) REFERENCES generation_runs(id) ON DELETE CASCADE
            );
            """
        )
        # Lightweight column migration if upgrading an older database file
        cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(questions)").fetchall()
        }
        if "room_type" not in cols:
            conn.execute(
                "ALTER TABLE questions ADD COLUMN room_type TEXT NOT NULL DEFAULT 'treasure_chamber'"
            )
        if "challenge_json" not in cols:
            conn.execute(
                "ALTER TABLE questions ADD COLUMN challenge_json TEXT NOT NULL DEFAULT '{}'"
            )


def save_document(
    filename: str,
    sha256: str,
    page_count: int,
    extracted_text: str,
    db_path: Path | None = None,
) -> int:
    init_db(db_path)
    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT id FROM documents WHERE sha256 = ?", (sha256,)
        ).fetchone()
        if existing:
            return int(existing["id"])

        cur = conn.execute(
            """
            INSERT INTO documents (filename, sha256, page_count, char_count, extracted_text, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (filename, sha256, page_count, len(extracted_text), extracted_text, _utc_now()),
        )
        return int(cur.lastrowid)


def create_run(
    document_id: int,
    seed: int,
    model_used: str,
    mode: str,
    requested_count: int,
    validated_count: int,
    rejected_count: int,
    export_path: str,
    db_path: Path | None = None,
) -> int:
    init_db(db_path)
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO generation_runs (
                document_id, seed, model_used, mode,
                requested_count, validated_count, rejected_count,
                export_path, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                document_id,
                seed,
                model_used,
                mode,
                requested_count,
                validated_count,
                rejected_count,
                export_path,
                _utc_now(),
            ),
        )
        return int(cur.lastrowid)


def save_questions(
    run_id: int,
    questions: list[dict[str, Any]],
    is_valid: bool,
    db_path: Path | None = None,
) -> None:
    init_db(db_path)
    with get_connection(db_path) as conn:
        for idx, q in enumerate(questions):
            challenge_meta = {
                "match_prompt": q.get("match_prompt", ""),
                "match_pairs": q.get("match_pairs", []),
                "sequence_steps": q.get("sequence_steps", []),
                "boss_rounds": q.get("boss_rounds", []),
            }
            conn.execute(
                """
                INSERT INTO questions (
                    run_id, question_index, q_type, room_type, topic, prompt,
                    choices_json, answer_json, challenge_json, explanation, source_excerpt,
                    relevance_score, is_valid, validation_notes
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    int(q.get("index", idx)),
                    str(q.get("type", "identification")),
                    str(q.get("room_type", "treasure_chamber")),
                    str(q.get("topic", "General")),
                    str(q.get("prompt", "")),
                    json.dumps(q.get("choices", []), ensure_ascii=False),
                    json.dumps(q.get("answer", ""), ensure_ascii=False),
                    json.dumps(challenge_meta, ensure_ascii=False),
                    str(q.get("explanation", "")),
                    str(q.get("source_excerpt", "")),
                    float(q.get("relevance_score", 0.0)),
                    1 if is_valid else 0,
                    str(q.get("validation_notes", "ok" if is_valid else "rejected")),
                ),
            )


def get_run_payload(run_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    init_db(db_path)
    with get_connection(db_path) as conn:
        run_row = conn.execute(
            """
            SELECT r.*, d.filename, d.sha256, d.page_count, d.char_count
            FROM generation_runs r
            JOIN documents d ON d.id = r.document_id
            WHERE r.id = ?
            """,
            (run_id,),
        ).fetchone()
        if not run_row:
            return None

        q_rows = conn.execute(
            """
            SELECT * FROM questions
            WHERE run_id = ? AND is_valid = 1
            ORDER BY question_index ASC, id ASC
            """,
            (run_id,),
        ).fetchall()

        questions_out = []
        for idx, row in enumerate(q_rows):
            challenge_meta = json.loads(row["challenge_json"] or "{}")
            q_item: dict[str, Any] = {
                "id": f"q_{run_id}_{idx + 1}",
                "index": idx,
                "type": row["q_type"],
                "room_type": row["room_type"],
                "topic": row["topic"],
                "prompt": row["prompt"],
                "choices": json.loads(row["choices_json"]),
                "answer": json.loads(row["answer_json"]),
                "explanation": row["explanation"],
                "source_excerpt": row["source_excerpt"],
                "relevance_score": round(float(row["relevance_score"]), 3),
            }
            if challenge_meta.get("match_prompt"):
                q_item["match_prompt"] = challenge_meta["match_prompt"]
            if challenge_meta.get("match_pairs"):
                q_item["match_pairs"] = challenge_meta["match_pairs"]
            if challenge_meta.get("sequence_steps"):
                q_item["sequence_steps"] = challenge_meta["sequence_steps"]
            if challenge_meta.get("boss_rounds"):
                q_item["boss_rounds"] = challenge_meta["boss_rounds"]
            questions_out.append(q_item)

        return {
            "schema_version": "1.0",
            "run_id": int(run_row["id"]),
            "seed": int(run_row["seed"]),
            "generated_at": run_row["created_at"],
            "mode": run_row["mode"],
            "model": run_row["model_used"],
            "source_document": {
                "filename": run_row["filename"],
                "sha256": run_row["sha256"],
                "page_count": int(run_row["page_count"]),
                "char_count": int(run_row["char_count"]),
            },
            "dungeon_config": {
                "question_count": len(questions_out),
                "recommended_challenge_rooms": max(0, len(questions_out) - 1),
                "has_boss_room": len(questions_out) >= 1,
                "total_rooms": 1 + len(questions_out) if len(questions_out) >= 1 else 2,
            },
            "validation_summary": {
                "requested": int(run_row["requested_count"]),
                "validated": int(run_row["validated_count"]),
                "rejected": int(run_row["rejected_count"]),
            },
            "questions": questions_out,
        }


def get_latest_run_payload(db_path: Path | None = None) -> dict[str, Any] | None:
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT id FROM generation_runs ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if not row:
            return None
        return get_run_payload(int(row["id"]), db_path)


def list_runs(limit: int = 25, db_path: Path | None = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT r.id, r.seed, r.mode, r.model_used, r.requested_count,
                   r.validated_count, r.rejected_count, r.export_path,
                   r.created_at, d.filename, d.page_count
            FROM generation_runs r
            JOIN documents d ON d.id = r.document_id
            ORDER BY r.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]


def export_run_json(payload: dict[str, Any], target_paths: list[Path]) -> list[str]:
    written: list[str] = []
    serialized = json.dumps(payload, indent=2, ensure_ascii=False)
    for path in target_paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(serialized, encoding="utf-8")
        written.append(str(path))
    return written
'''

BACKEND_PDF_PROCESSOR_PY = r'''
"""
PDF Validation & Reading-Order Text Extraction for KnowBound.

Rejects:
  - Unsupported file types (non-.pdf or missing %PDF- magic header)
  - Missing or empty files
  - Corrupted / unreadable PDF streams
  - Password-protected / encrypted PDFs
  - Image-only scanned PDFs (no extractable text layer)
  - Documents with insufficient educational text

Uses `pypdf` when installed and includes a pure-Python fallback parser
supporting FlateDecode compressed streams and BT/ET text operators so the
pipeline works out-of-the-box even in minimal Python environments.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
import zlib

from config import MIN_EXTRACTED_CHARS


class PDFValidationError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class PDFExtractionResult:
    filename: str
    sha256: str
    page_count: int
    text: str
    paragraphs: list[str]


def _normalize_text(raw_text: str) -> str:
    # Fix common hyphenated line wraps across lines
    text = re.sub(r"-\s*\n\s*", "", raw_text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Collapse excessive horizontal whitespace per line
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    # Preserve paragraph breaks while joining soft-wrapped lines
    paragraphs: list[str] = []
    buf: list[str] = []
    for line in lines:
        if not line:
            if buf:
                paragraphs.append(" ".join(buf))
                buf = []
        else:
            buf.append(line)
    if buf:
        paragraphs.append(" ".join(buf))
    return "\n\n".join(paragraphs).strip()


def _decode_pdf_literal(literal: str) -> str:
    out: list[str] = []
    i = 0
    n = len(literal)
    while i < n:
        ch = literal[i]
        if ch == "\\" and i + 1 < n:
            nxt = literal[i + 1]
            if nxt in ("n", "r", "t", "b", "f"):
                mapping = {"n": "\n", "r": " ", "t": "\t", "b": "", "f": "\n"}
                out.append(mapping[nxt])
                i += 2
                continue
            elif nxt in ("\\", "(", ")"):
                out.append(nxt)
                i += 2
                continue
            elif nxt.isdigit():
                oct_digits = literal[i + 1 : i + 4]
                if re.fullmatch(r"[0-7]{1,3}", oct_digits):
                    out.append(chr(int(oct_digits, 8)))
                    i += 1 + len(oct_digits)
                    continue
        out.append(ch)
        i += 1
    return "".join(out)


def _extract_text_from_content_stream(stream_text: str) -> str:
    # Collect text blocks inside BT ... ET in reading order
    chunks: list[str] = []
    blocks = re.findall(r"\bBT\b(.*?)\bET\b", stream_text, flags=re.DOTALL)
    if not blocks:
        blocks = [stream_text]

    for block in blocks:
        # Match either [(...) -120 (...)] TJ or (...) Tj / ' / "
        for match in re.finditer(
            r"\[((?:[^\[\]]|\([^)]*\))*)\]\s*TJ|\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*(?:Tj|'|\"|\n)",
            block,
            flags=re.DOTALL,
        ):
            if match.group(1) is not None:
                arr = match.group(1)
                parts = re.findall(r"\(([^()\\]*(?:\\.[^()\\]*)*)\)", arr)
                if parts:
                    chunks.append("".join(_decode_pdf_literal(p) for p in parts))
            elif match.group(2) is not None:
                chunks.append(_decode_pdf_literal(match.group(2)))

        # Treat T* / TD / Td as line separation hints
        if chunks and not chunks[-1].endswith("\n"):
            chunks.append("\n")

    return " ".join(chunks)


def _extract_with_pypdf(raw_bytes: bytes) -> tuple[int, str, bool]:
    from pypdf import PdfReader  # type: ignore
    import io

    try:
        reader = PdfReader(io.BytesIO(raw_bytes), strict=False)
    except Exception as exc:
        raise PDFValidationError(
            "CORRUPTED_PDF",
            f"Unable to parse PDF structure: {exc}",
        ) from exc

    if getattr(reader, "is_encrypted", False):
        raise PDFValidationError(
            "PASSWORD_PROTECTED",
            "This PDF is password-protected or encrypted. Please remove the password and upload an unlocked PDF.",
        )

    page_count = len(reader.pages)
    if page_count == 0:
        raise PDFValidationError(
            "CORRUPTED_PDF",
            "The PDF contains zero readable pages.",
        )

    has_images = False
    page_texts: list[str] = []
    for page in reader.pages:
        try:
            txt = page.extract_text() or ""
            page_texts.append(txt)
            if getattr(page, "images", None):
                if len(page.images) > 0:
                    has_images = True
        except Exception:
            continue

    combined = "\n\n".join(t for t in page_texts if t.strip())
    return page_count, combined, has_images


def _extract_with_stdlib_fallback(raw_bytes: bytes) -> tuple[int, str, bool]:
    # Check basic trailer / EOF integrity
    if b"%PDF-" not in raw_bytes[:1024]:
        raise PDFValidationError(
            "INVALID_FILE",
            "File does not start with a valid %PDF- header.",
        )

    if b"%%EOF" not in raw_bytes[-4096:] and b"endobj" not in raw_bytes:
        raise PDFValidationError(
            "CORRUPTED_PDF",
            "PDF appears truncated or corrupted (missing PDF object trailer / %%EOF).",
        )

    # Detect encryption dictionary
    if re.search(rb"/Encrypt\s+(\d+\s+\d+\s+R|<<)", raw_bytes):
        raise PDFValidationError(
            "PASSWORD_PROTECTED",
            "This PDF is password-protected or encrypted (/Encrypt marker detected). Please upload an unencrypted PDF.",
        )

    # Estimate page count from /Type /Page objects
    page_matches = re.findall(rb"/Type\s*/Page\b(?!s)", raw_bytes)
    page_count = max(1, len(page_matches))

    has_images = bool(re.search(rb"/Subtype\s*/Image\b", raw_bytes))

    # Extract streams (FlateDecode or uncompressed)
    extracted_parts: list[str] = []
    stream_pattern = re.compile(rb"(<<.*?>>)\s*stream\r?\n(.*?)\r?\nendstream", re.DOTALL)
    found_streams = list(stream_pattern.finditer(raw_bytes))

    if not found_streams and b"stream" in raw_bytes:
        raise PDFValidationError(
            "CORRUPTED_PDF",
            "PDF contains malformed stream blocks that could not be decoded.",
        )

    for match in found_streams:
        header = match.group(1)
        payload = match.group(2)

        # Skip raw image binary streams
        if b"/Subtype /Image" in header or b"/Subtype/Image" in header:
            has_images = True
            continue

        decoded_bytes = payload
        if b"/FlateDecode" in header:
            try:
                decoded_bytes = zlib.decompress(payload)
            except zlib.error:
                # Some PDFs include trailing whitespace before endstream
                try:
                    decoded_bytes = zlib.decompress(payload.rstrip(b"\r\n "))
                except zlib.error:
                    continue

        decoded_text = decoded_bytes.decode("latin-1", errors="ignore")
        if "BT" in decoded_text or "Tj" in decoded_text or "TJ" in decoded_text:
            text_chunk = _extract_text_from_content_stream(decoded_text)
            if text_chunk.strip():
                extracted_parts.append(text_chunk)

    combined = "\n\n".join(extracted_parts)
    return page_count, combined, has_images


def validate_and_extract_pdf(pdf_path: str | Path) -> PDFExtractionResult:
    path = Path(pdf_path)
    if not path.exists() or not path.is_file():
        raise PDFValidationError("FILE_NOT_FOUND", f"PDF file not found: {path}")

    if path.suffix.lower() != ".pdf":
        raise PDFValidationError(
            "INVALID_EXTENSION",
            f"Unsupported file extension '{path.suffix}'. Please upload a .pdf file.",
        )

    raw_bytes = path.read_bytes()
    if len(raw_bytes) == 0:
        raise PDFValidationError("EMPTY_FILE", "Uploaded PDF file is empty (0 bytes).")

    if not raw_bytes.lstrip().startswith(b"%PDF-"):
        raise PDFValidationError(
            "INVALID_FILE",
            "Unsupported or corrupted file: missing %PDF- signature.",
        )

    sha256 = hashlib.sha256(raw_bytes).hexdigest()

    used_pypdf = False
    try:
        import pypdf  # type: ignore  # noqa: F401
        used_pypdf = True
    except ImportError:
        used_pypdf = False

    if used_pypdf:
        page_count, raw_text, has_images = _extract_with_pypdf(raw_bytes)
    else:
        page_count, raw_text, has_images = _extract_with_stdlib_fallback(raw_bytes)

    normalized = _normalize_text(raw_text)
    alnum_count = len(re.findall(r"[A-Za-z0-9]", normalized))

    if alnum_count == 0 or len(normalized) < MIN_EXTRACTED_CHARS:
        if has_images or alnum_count < 20:
            raise PDFValidationError(
                "IMAGE_ONLY_SCANNED",
                "No readable text layer found. This PDF appears to be an image-only or scanned document. Please provide a text-based PDF.",
            )
        raise PDFValidationError(
            "INSUFFICIENT_TEXT",
            f"Extracted text is too short ({len(normalized)} chars; minimum {MIN_EXTRACTED_CHARS} required) to generate educational questions.",
        )

    paragraphs = [p.strip() for p in normalized.split("\n\n") if p.strip()]
    return PDFExtractionResult(
        filename=path.name,
        sha256=sha256,
        page_count=page_count,
        text=normalized,
        paragraphs=paragraphs,
    )
'''

BACKEND_QUESTION_GENERATOR_PY = r'''
"""
AI Question & Answer Generator for KnowBound.

Generates educational questions grounded in extracted PDF text across the
Chapter 1 assessment types and maps them to KnowBound's 5 reusable dungeon rooms:
  1. monster_arena    (Match the Following — monster drops orb for 1 of 3 holes)
  2. treasure_chamber (Choose the Correct Chest — multiple-choice chest trap trial)
  3. ancient_trial    (Solve the Sequence — ordered floor pressure plates)
  4. archers_trial    (Hit the Correct Answer — bow/projectile targets)
  5. boss_chamber     (Guardian's Chamber — multi-round educational boss battle)

API KEY USAGE:
  Reads `GEMINI_API_KEY` via `config.get_api_key()`. When the key is still
  `YOUR_AI_API_KEY_HERE` (or blank), automatically runs the deterministic
  source-grounded offline fallback generator.
"""

from __future__ import annotations

import json
import random
import re
from typing import Any
import urllib.error
import urllib.request

from config import GEMINI_MODEL, get_api_key, is_placeholder_key

SUPPORTED_TYPES = ("multiple_choice", "enumeration", "identification")
CHALLENGE_ROOM_ROTATION = (
    "monster_arena",
    "treasure_chamber",
    "ancient_trial",
    "archers_trial",
)

STOPWORDS = {
    "the", "and", "that", "this", "with", "from", "into", "their", "there",
    "which", "these", "those", "have", "has", "had", "were", "was", "are",
    "for", "not", "but", "about", "such", "also", "when", "where", "they",
    "them", "been", "being", "more", "most", "some", "each", "many", "only",
    "than", "then", "over", "under", "between", "through", "during", "while",
    "used", "using", "called", "known", "refers", "system", "process",
}


def _build_random_room_sequence(total_count: int, seed: int) -> list[str]:
    """Build a seeded random sequence of challenge rooms ending with boss_chamber."""
    if total_count <= 1:
        return ["boss_chamber"]
    rng = random.Random(seed)
    seq: list[str] = []
    needed_challenges = total_count - 1
    while len(seq) < needed_challenges:
        batch = list(CHALLENGE_ROOM_ROTATION)
        rng.shuffle(batch)
        if seq and batch[0] == seq[-1] and len(batch) > 1:
            batch[0], batch[1] = batch[1], batch[0]
        seq.extend(batch)
    return seq[:needed_challenges] + ["boss_chamber"]


def estimate_question_count(extracted_text: str, seed: int = 42) -> int:
    """Scale question count (3..12) from PDF length, sentence density, and topics."""
    sentences = _split_sentences(extracted_text)
    headings, _ = _extract_topic_and_terms(extracted_text)
    char_based = len(extracted_text.strip()) // 220
    sent_based = round(len(sentences) * 0.75) + max(0, len(headings) - 1)
    base = max(char_based, sent_based)
    rng = random.Random(seed)
    jitter = rng.choice([-1, 0, 1]) if base >= 5 else 0
    return max(3, min(12, int(base + jitter)))


def _build_gemini_prompt(extracted_text: str, count: int) -> str:
    clipped = extracted_text[:18000]
    if count <= 0:
        count_instruction = (
            "Determine an appropriate number of grounded study challenges between 3 and 12 "
            "proportional to the length and concept density of the source text "
            "(short 1-page notes: 3-4 items; medium chapters: 5-7 items; dense chapters: 8-12 items)."
        )
    else:
        count_instruction = (
            f"Generate approximately {count} grounded study challenges strictly based on the source text below."
        )
    return (
        "You are an educational game level designer for KnowBound.\n"
        f"{count_instruction}\n"
        "Randomize challenge room_type choices across: 'monster_arena', 'treasure_chamber', "
        "'ancient_trial', and 'archers_trial', and use 'boss_chamber' for the final item.\n"
        "Return ONLY valid JSON as an array of objects with these exact keys:\n"
        "  - type: 'multiple_choice' | 'enumeration' | 'identification'\n"
        "  - room_type: 'monster_arena' | 'treasure_chamber' | 'ancient_trial' | 'archers_trial' | 'boss_chamber'\n"
        "  - topic: short topic label from the text\n"
        "  - prompt: clear question or puzzle instruction string\n"
        "  - choices: array of 3-4 distinct option strings (for ancient_trial pressure plates, provide shuffled steps)\n"
        "  - answer: exact matching option string (or ordered array of 3 strings for ancient_trial/enumeration)\n"
        "  - explanation: 1-2 sentence explanation citing the source text\n"
        "  - source_excerpt: verbatim short sentence or clause copied from the source text\n\n"
        "SOURCE TEXT:\n"
        f"{clipped}"
    )


def _call_gemini_api(extracted_text: str, count: int, api_key: str) -> list[dict[str, Any]]:
    prompt = _build_gemini_prompt(extracted_text, count)

    # Prefer official google-genai SDK when installed
    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore

        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.3,
            ),
        )
        raw_json = response.text or "[]"
        parsed = json.loads(raw_json)
        if isinstance(parsed, dict) and "questions" in parsed:
            parsed = parsed["questions"]
        if isinstance(parsed, list):
            return parsed
    except ImportError:
        pass

    # Stdlib HTTPS fallback so real Gemini API calls work without extra SDK installs
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{GEMINI_MODEL}:generateContent?key={api_key}"
    )
    body = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.3,
            },
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Gemini API HTTP {exc.code}: {detail}") from exc

    candidates = payload.get("candidates", [])
    if not candidates:
        raise RuntimeError("Gemini API returned no candidates.")

    text_out = (
        candidates[0]
        .get("content", {})
        .get("parts", [{}])[0]
        .get("text", "[]")
    )
    parsed = json.loads(text_out)
    if isinstance(parsed, dict) and "questions" in parsed:
        parsed = parsed["questions"]
    if not isinstance(parsed, list):
        raise RuntimeError("Gemini API response did not contain a JSON list.")
    return parsed


def _split_sentences(text: str) -> list[str]:
    raw = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [s.strip() for s in raw if len(s.strip()) >= 25]


def _extract_topic_and_terms(text: str) -> tuple[list[str], list[str]]:
    headings: list[str] = []
    for match in re.finditer(r"Chapter\s+\d+\s*:\s*([A-Z][A-Za-z0-9\s,&-]{3,52})", text):
        headings.append(match.group(1).strip())
    for line in text.splitlines():
        clean = line.strip()
        if 4 <= len(clean) <= 64 and not clean.endswith(".") and clean[0].isupper():
            if clean not in headings:
                headings.append(clean)

    words = re.findall(r"\b[A-Za-z][A-Za-z0-9_-]{3,}\b", text)
    freq: dict[str, int] = {}
    canonical: dict[str, str] = {}
    for w in words:
        low = w.lower()
        if low in STOPWORDS:
            continue
        freq[low] = freq.get(low, 0) + 1
        if low not in canonical or w[0].isupper():
            canonical[low] = w

    ranked = sorted(freq.keys(), key=lambda k: (-freq[k], k))
    terms = [canonical[k] for k in ranked]
    return headings or ["Core Concepts"], terms


def _build_mc_from_source(
    idx: int,
    sentences: list[str],
    def_items: list[tuple[str, str, str]],
    pool_terms: list[str],
    rng: random.Random,
    choice_count: int = 4,
    prompt_prefix: str = "",
) -> dict[str, Any]:
    if def_items:
        term, desc, sent = def_items[idx % len(def_items)]
        clean_desc = desc[0].lower() + desc[1:] if desc else ""
        prompt = f"{prompt_prefix}Which concept is defined as: {clean_desc}?"
        answer = term
        excerpt = sent
    else:
        sent = sentences[idx % len(sentences)]
        cand_words = [
            w for w in re.findall(r"\b[A-Za-z][A-Za-z0-9-]{4,}\b", sent)
            if w.lower() not in STOPWORDS
        ]
        answer = cand_words[0] if cand_words else pool_terms[idx % len(pool_terms)]
        masked = re.sub(rf"\b{re.escape(answer)}\b", "______", sent, count=1)
        prompt = f"{prompt_prefix}Complete the concept: \"{masked}\""
        excerpt = sent

    distractors = [t for t in pool_terms if t.lower() != answer.lower()]
    rng.shuffle(distractors)
    choices = [answer] + distractors[: max(2, choice_count - 1)]
    while len(choices) < choice_count:
        choices.append(f"Option {len(choices) + 1}")
    rng.shuffle(choices)

    return {
        "prompt": prompt,
        "choices": choices,
        "answer": answer,
        "explanation": f"Directly supported by the source text: \"{excerpt}\"",
        "source_excerpt": excerpt,
    }


def _enrich_room_metadata(
    items: list[dict[str, Any]],
    extracted_text: str,
    seed: int,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    sentences = _split_sentences(extracted_text) or [extracted_text.strip()]
    headings, key_terms = _extract_topic_and_terms(extracted_text)

    def_items: list[tuple[str, str, str]] = []
    for sent in sentences:
        m = re.match(
            r"^([A-Z][A-Za-z0-9\s-]{2,42}?)\s+(?:is|are|refers to|means|represents)\s+(.+)$",
            sent,
        )
        if m:
            raw_term = m.group(1).strip()
            term = re.sub(r"^(?:The|An|A)\s+", "", raw_term).strip()
            desc = m.group(2).strip().rstrip(".")
            if 2 <= len(term) <= 45 and len(desc) >= 12:
                def_items.append((term, desc, sent))

    pool_terms = list(
        dict.fromkeys(
            [t for t, _, _ in def_items]
            + [t for t in key_terms if t[0].isupper() and len(t) >= 4]
            + [t for t in key_terms if len(t) >= 5]
        )
    )
    while len(pool_terms) < 8:
        pool_terms.extend(["Validation", "Pipeline", "Extraction", "Architecture", "Dungeon", "Schema"])

    total = len(items)
    room_seq = _build_random_room_sequence(total, seed)
    enriched: list[dict[str, Any]] = []
    for idx, raw in enumerate(items):
        item = dict(raw)
        room_type = room_seq[idx] if idx < len(room_seq) else "boss_chamber"
        item["room_type"] = room_type
        item.setdefault("topic", headings[idx % len(headings)])

        if room_type == "monster_arena":
            choices = [str(c).strip() for c in item.get("choices", []) if str(c).strip()]
            ans = str(item.get("answer", "")).strip()
            if len(choices) < 3 or ans not in choices:
                mc = _build_mc_from_source(idx, sentences, def_items, pool_terms, rng, choice_count=3)
                choices = mc["choices"]
                ans = mc["answer"]
                item.setdefault("prompt", mc["prompt"])
                item.setdefault("explanation", mc["explanation"])
                item.setdefault("source_excerpt", mc["source_excerpt"])
            else:
                choices = choices[:3]
            if not item.get("match_prompt"):
                item["match_prompt"] = item.get("prompt", "Match the monster's dropped core to the right pedestal:")
            if not item.get("match_pairs"):
                pairs = [{"term": ans, "clue": item.get("prompt", ans)}]
                for opt in choices:
                    if opt != ans:
                        pairs.append({"term": opt, "clue": f"Distractor concept: {opt}"})
                item["match_pairs"] = pairs
            item["choices"] = choices
            item["answer"] = ans
            item["type"] = "multiple_choice"

        elif room_type == "ancient_trial":
            steps = item.get("sequence_steps") or item.get("answer")
            if isinstance(steps, str):
                steps = [s.strip() for s in re.split(r"[,;\n]+", steps) if s.strip()]
            if not isinstance(steps, list) or len(steps) < 2:
                steps = pool_terms[:3]
            clean_steps = [str(s).strip() for s in steps[:4] if str(s).strip()]
            shuffled = list(clean_steps)
            rng.shuffle(shuffled)
            if shuffled == clean_steps and len(shuffled) >= 2:
                shuffled[0], shuffled[1] = shuffled[1], shuffled[0]
            item["sequence_steps"] = clean_steps
            item["answer"] = clean_steps
            item["choices"] = shuffled
            item["type"] = "enumeration"

        elif room_type == "boss_chamber":
            rounds = item.get("boss_rounds")
            if not isinstance(rounds, list) or len(rounds) < 2:
                rounds = []
                for r_idx in range(3):
                    mc_round = _build_mc_from_source(
                        idx + r_idx + 1,
                        sentences,
                        def_items,
                        pool_terms,
                        rng,
                        choice_count=4,
                        prompt_prefix=f"Boss Strike {r_idx + 1}: ",
                    )
                    rounds.append(mc_round)
            item["boss_rounds"] = rounds
            item["prompt"] = rounds[0]["prompt"]
            item["choices"] = rounds[0]["choices"]
            item["answer"] = rounds[0]["answer"]
            item["explanation"] = rounds[0]["explanation"]
            item["source_excerpt"] = rounds[0]["source_excerpt"]
            item["type"] = "multiple_choice"

        else:
            # treasure_chamber & archers_trial -> 4 distinct choice options
            choices = [str(c).strip() for c in item.get("choices", []) if str(c).strip()]
            ans = str(item.get("answer", "")).strip()
            if len(choices) < 3 or ans not in choices:
                mc = _build_mc_from_source(idx, sentences, def_items, pool_terms, rng, choice_count=4)
                item["prompt"] = item.get("prompt") or mc["prompt"]
                item["choices"] = mc["choices"]
                item["answer"] = mc["answer"]
                item["explanation"] = item.get("explanation") or mc["explanation"]
                item["source_excerpt"] = item.get("source_excerpt") or mc["source_excerpt"]
            item["type"] = "multiple_choice"

        enriched.append(item)
    return enriched


def _generate_offline_fallback(
    extracted_text: str,
    count: int,
    seed: int,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    sentences = _split_sentences(extracted_text)
    headings, key_terms = _extract_topic_and_terms(extracted_text)

    if not sentences:
        sentences = [extracted_text.strip()]

    # Discover definition sentences ("X is ...", "X refers to ...")
    def_items: list[tuple[str, str, str]] = []
    for sent in sentences:
        m = re.match(
            r"^([A-Z][A-Za-z0-9\s-]{2,42}?)\s+(?:is|are|refers to|means|represents)\s+(.+)$",
            sent,
        )
        if m:
            raw_term = m.group(1).strip()
            term = re.sub(r"^(?:The|An|A)\s+", "", raw_term).strip()
            desc = m.group(2).strip().rstrip(".")
            if 2 <= len(term) <= 45 and len(desc) >= 12:
                def_items.append((term, desc, sent))

    # Discover list/enumeration sentences ("include A, B, and C")
    enum_items: list[tuple[str, list[str], str]] = []
    for sent in sentences:
        m = re.search(
            r"(?:include|includes|consist of|consists of|stages|steps|components|types|phases)\s*:?\s+([^.]+)",
            sent,
            flags=re.IGNORECASE,
        )
        if m:
            raw_list = m.group(1)
            parts = [
                re.sub(r"^(?:and|or)\s+", "", p.strip(), flags=re.IGNORECASE).strip(" .:;()")
                for p in re.split(r",|\band\b", raw_list)
            ]
            items = [p for p in parts if 2 <= len(p) <= 45]
            if len(items) >= 2:
                enum_items.append((sent, items[:3], sent))

    defined_terms = [t for t, _, _ in def_items]
    cap_terms = [t for t in key_terms if t[0].isupper() and len(t) >= 4]
    pool_terms = list(dict.fromkeys(defined_terms + cap_terms + [t for t in key_terms if len(t) >= 5]))
    while len(pool_terms) < 8:
        pool_terms.extend(["Validation", "Pipeline", "Extraction", "Architecture", "Dungeon", "Schema"])

    effective_count = count if count > 0 else estimate_question_count(extracted_text, seed)
    room_seq = _build_random_room_sequence(effective_count, seed)

    generated: list[dict[str, Any]] = []
    for idx in range(effective_count):
        room_type = room_seq[idx]
        topic = headings[idx % len(headings)]

        if room_type == "monster_arena":
            mc = _build_mc_from_source(
                idx,
                sentences,
                def_items,
                pool_terms,
                rng,
                choice_count=3,
                prompt_prefix="Match the Fallen Monster's Core: ",
            )
            generated.append(
                {
                    "index": idx,
                    "type": "multiple_choice",
                    "room_type": "monster_arena",
                    "topic": topic,
                    "prompt": mc["prompt"],
                    "match_prompt": mc["prompt"],
                    "choices": mc["choices"],
                    "answer": mc["answer"],
                    "explanation": mc["explanation"],
                    "source_excerpt": mc["source_excerpt"],
                }
            )

        elif room_type == "ancient_trial":
            if enum_items:
                sent, items, excerpt = enum_items[idx % len(enum_items)]
                lead = sent.split(items[0])[0].strip(" :,-")
                prompt = f"Step on the plates in the exact order mentioned ({lead}):"
                answer_list = items[:3]
            else:
                sent = sentences[idx % len(sentences)]
                cand_words = []
                for w in re.findall(r"\b[A-Za-z][A-Za-z0-9-]{4,}\b", sent):
                    if w.lower() not in STOPWORDS and w.lower() not in [c.lower() for c in cand_words]:
                        cand_words.append(w)
                answer_list = cand_words[:3] if len(cand_words) >= 3 else pool_terms[:3]
                prompt = f"Activate these {len(answer_list)} '{topic}' concepts in reading order:"
                excerpt = sent

            shuffled = list(answer_list)
            rng.shuffle(shuffled)
            generated.append(
                {
                    "index": idx,
                    "type": "enumeration",
                    "room_type": "ancient_trial",
                    "topic": topic,
                    "prompt": prompt,
                    "choices": shuffled,
                    "sequence_steps": answer_list,
                    "answer": answer_list,
                    "explanation": f"These steps appear in sequence in the source material: \"{excerpt}\"",
                    "source_excerpt": excerpt,
                }
            )

        elif room_type == "boss_chamber":
            rounds = []
            for r_idx in range(3):
                mc_round = _build_mc_from_source(
                    idx + r_idx,
                    sentences,
                    def_items,
                    pool_terms,
                    rng,
                    choice_count=4,
                    prompt_prefix=f"Boss Phase {r_idx + 1}: ",
                )
                rounds.append(mc_round)
            generated.append(
                {
                    "index": idx,
                    "type": "multiple_choice",
                    "room_type": "boss_chamber",
                    "topic": topic,
                    "prompt": rounds[0]["prompt"],
                    "choices": rounds[0]["choices"],
                    "answer": rounds[0]["answer"],
                    "boss_rounds": rounds,
                    "explanation": rounds[0]["explanation"],
                    "source_excerpt": rounds[0]["source_excerpt"],
                }
            )

        else:  # treasure_chamber or archers_trial
            prefix = (
                "Open the Chest Matching: "
                if room_type == "treasure_chamber"
                else "Shoot the Target Matching: "
            )
            mc = _build_mc_from_source(
                idx,
                sentences,
                def_items,
                pool_terms,
                rng,
                choice_count=4,
                prompt_prefix=prefix,
            )
            generated.append(
                {
                    "index": idx,
                    "type": "multiple_choice",
                    "room_type": room_type,
                    "topic": topic,
                    "prompt": mc["prompt"],
                    "choices": mc["choices"],
                    "answer": mc["answer"],
                    "explanation": mc["explanation"],
                    "source_excerpt": mc["source_excerpt"],
                }
            )

    return _enrich_room_metadata(generated, extracted_text, seed=seed)


def generate_questions(
    extracted_text: str,
    count: int = 0,
    seed: int = 42,
) -> tuple[list[dict[str, Any]], str, str]:
    """
    Returns (questions, mode, model_used).
    When `count <= 0`, scales dynamically to PDF content length (or AI output count).
    `mode` is either 'ai' or 'offline_fallback'.
    """
    api_key = get_api_key()
    if is_placeholder_key(api_key):
        items = _generate_offline_fallback(extracted_text, count=count, seed=seed)
        return items, "offline_fallback", "deterministic-fallback"

    try:
        items = _call_gemini_api(extracted_text, count=count, api_key=api_key)
        if not items:
            raise RuntimeError("Gemini returned empty question list.")
        return _enrich_room_metadata(items, extracted_text, seed=seed), "ai", GEMINI_MODEL
    except Exception as exc:
        # Preserve pipeline testability while surfacing reason in explanation/logs
        print(f"[KnowBound] AI call failed ({exc}); using offline fallback.", flush=True)
        items = _generate_offline_fallback(extracted_text, count=count, seed=seed)
        return items, "offline_fallback", f"fallback-after-error:{GEMINI_MODEL}"
'''

BACKEND_VALIDATOR_PY = r'''
"""
Content Validation Pipeline for KnowBound.

Validates generated Q&A pairs against the extracted PDF text before DB storage
and JSON export:
  1. Structural schema check (valid type, non-empty prompt/topic/explanation)
  2. Answer consistency check (MC answer must exist in choices; enumeration must
     contain >= 2 distinct answers; identification must be non-empty)
  3. Source relevance check (keyword overlap against extracted PDF text)
"""

from __future__ import annotations

import re
from typing import Any

from config import MIN_RELEVANCE_SCORE

VALID_TYPES = {"multiple_choice", "enumeration", "identification"}

STOPWORDS = {
    "the", "and", "that", "this", "with", "from", "into", "their", "there",
    "which", "these", "those", "have", "has", "had", "were", "was", "are",
    "for", "not", "but", "about", "what", "when", "where", "who", "whom",
    "identify", "list", "enumerate", "term", "statement", "passage", "option",
}


def _keywords(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]{3,}", text.lower())
    return {t for t in tokens if t not in STOPWORDS}


def compute_relevance_score(question: dict[str, Any], source_text: str) -> float:
    source_tokens = _keywords(source_text)
    if not source_tokens:
        return 0.0

    answer = question.get("answer", "")
    answer_text = " ".join(answer) if isinstance(answer, list) else str(answer)
    probe = " ".join(
        [
            str(question.get("prompt", "")),
            answer_text,
            str(question.get("source_excerpt", "")),
        ]
    )
    probe_tokens = _keywords(probe)
    if not probe_tokens:
        return 0.0

    overlap = probe_tokens.intersection(source_tokens)
    score = len(overlap) / len(probe_tokens)

    # Bonus if verbatim excerpt appears in source text
    excerpt = str(question.get("source_excerpt", "")).strip()
    if len(excerpt) >= 15 and excerpt.lower() in source_text.lower():
        score = min(1.0, score + 0.25)

    return round(score, 3)


def validate_questions(
    questions: list[dict[str, Any]],
    source_text: str,
    min_relevance: float = MIN_RELEVANCE_SCORE,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    valid: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []

    for idx, raw in enumerate(questions):
        item = dict(raw)
        item.setdefault("index", idx)
        q_type = str(item.get("type", "")).strip()
        prompt = str(item.get("prompt", "")).strip()
        topic = str(item.get("topic", "")).strip()
        explanation = str(item.get("explanation", "")).strip()
        excerpt = str(item.get("source_excerpt", "")).strip()
        choices = item.get("choices", [])
        answer = item.get("answer")

        reasons: list[str] = []

        if q_type not in VALID_TYPES:
            reasons.append(f"Unsupported question type '{q_type}'.")
        if len(prompt) < 8:
            reasons.append("Prompt is missing or too short.")
        if not topic:
            reasons.append("Topic is empty.")
        if not explanation:
            reasons.append("Explanation is empty.")

        if q_type == "multiple_choice":
            if not isinstance(choices, list) or len(choices) < 3:
                reasons.append("Multiple choice requires at least 3 distinct choices.")
            else:
                clean_choices = [str(c).strip() for c in choices if str(c).strip()]
                if len(set(c.lower() for c in clean_choices)) < 3:
                    reasons.append("Multiple choice contains duplicate or empty options.")
                ans_str = str(answer or "").strip()
                matched = next(
                    (c for c in clean_choices if c.lower() == ans_str.lower()),
                    None,
                )
                if matched is None:
                    reasons.append("Multiple choice answer does not match any choice.")
                else:
                    item["choices"] = clean_choices
                    item["answer"] = matched

        elif q_type == "enumeration":
            if isinstance(answer, str):
                ans_list = [a.strip() for a in re.split(r"[,;\n]+", answer) if a.strip()]
            elif isinstance(answer, list):
                ans_list = [str(a).strip() for a in answer if str(a).strip()]
            else:
                ans_list = []

            if len(ans_list) < 2:
                reasons.append("Enumeration must include at least 2 answer items.")
            else:
                item["answer"] = ans_list
                if isinstance(choices, list) and len(choices) >= len(ans_list):
                    item["choices"] = [str(c).strip() for c in choices if str(c).strip()]
                else:
                    item["choices"] = list(ans_list)

        elif q_type == "identification":
            ans_str = str(answer or "").strip()
            if not ans_str:
                reasons.append("Identification answer cannot be empty.")
            else:
                item["answer"] = ans_str
                item["choices"] = []

        relevance = compute_relevance_score(item, source_text)
        item["relevance_score"] = relevance
        if relevance < min_relevance:
            reasons.append(
                f"Low source relevance ({relevance:.2f} < {min_relevance:.2f})."
            )

        if not excerpt:
            item["source_excerpt"] = source_text[:180].strip()

        if reasons:
            item["validation_notes"] = "; ".join(reasons)
            rejected.append(item)
        else:
            item["index"] = len(valid)
            item["validation_notes"] = "ok"
            valid.append(item)

    return valid, rejected
'''

BACKEND_CREATE_SAMPLE_PDF_PY = r'''
"""
Creates a genuine multi-page educational PDF (`sample_study_guide.pdf`) using
only the Python standard library (`zlib`) so you can immediately test the full
PDF validation -> extraction -> Q&A generation -> SQLite -> JSON -> Godot 4.6
pipeline without hunting for an external PDF file.
"""

from __future__ import annotations

from pathlib import Path
import zlib


def _build_pdf_page_stream(lines: list[str]) -> bytes:
    commands = ["BT", "/F1 12 Tf", "50 750 Td", "18 TL"]
    for idx, line in enumerate(lines):
        escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        if idx == 0:
            commands.append(f"({escaped}) Tj")
        else:
            commands.append(f"T* ({escaped}) Tj")
    commands.append("ET")
    raw = "\n".join(commands).encode("latin-1")
    return zlib.compress(raw)


def generate_sample_pdf(output_path: str | Path = "sample_study_guide.pdf") -> Path:
    pages_lines = [
        [
            "KnowBound Sample Study Guide - Chapter 1: Operating Systems",
            "An Operating System is system software that manages computer hardware and",
            "software resources while providing common services for computer programs.",
            "The Kernel is the core component of an operating system that directly",
            "controls memory allocation, CPU scheduling, and device input/output.",
            "Primary operating system functions include process management, memory",
            "management, file system organization, and device driver coordination.",
        ],
        [
            "Chapter 2: Process Scheduling and Virtual Memory",
            "Context Switching is the procedure of saving the state of a running process",
            "and restoring the saved state of another process on the CPU.",
            "Virtual Memory is a memory management capability that maps virtual addresses",
            "used by a program into physical addresses in main computer memory.",
            "Common CPU scheduling algorithms include First-Come First-Served, Shortest",
            "Job Next, Priority Scheduling, and Round Robin time slicing.",
        ],
    ]

    objects: list[bytes] = []
    # 1: Catalog, 2: Pages, 3: Font, then (Page + Stream) pairs
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    kids = " ".join(f"{4 + i * 2} 0 R" for i in range(len(pages_lines)))
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages_lines)} >>".encode("ascii"))
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    for i, lines in enumerate(pages_lines):
        page_obj_num = 4 + i * 2
        stream_obj_num = page_obj_num + 1
        compressed = _build_pdf_page_stream(lines)
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {stream_obj_num} 0 R >>".encode("ascii")
        )
        objects.append(
            f"<< /Length {len(compressed)} /Filter /FlateDecode >>\nstream\n".encode("ascii")
            + compressed
            + b"\nendstream"
        )

    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for idx, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{idx} 0 obj\n".encode("ascii"))
        out.extend(obj)
        out.extend(b"\nendobj\n")

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )

    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(bytes(out))
    return target


if __name__ == "__main__":
    dest = generate_sample_pdf(Path(__file__).resolve().parent / "sample_study_guide.pdf")
    print(f"Created sample PDF at: {dest}")
'''

BACKEND_SERVER_PY = r'''
"""
KnowBound Backend Pipeline CLI & Local HTTP Service.

Usage (CLI):
  python3 server.py --pdf sample_study_guide.pdf --count 6 --seed 42

Usage (HTTP Server for Godot 4.6 integration):
  python3 server.py --serve
"""

from __future__ import annotations

import argparse
from email.parser import BytesParser
from email.policy import default as email_policy
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import tempfile
from typing import Any
from urllib.parse import urlparse

from config import (
    DEFAULT_QUESTION_COUNT,
    EXPORT_DIR,
    GODOT_DATA_PATH,
    SERVER_HOST,
    SERVER_PORT,
    get_api_key,
    is_placeholder_key,
)
from db import (
    create_run,
    export_run_json,
    get_latest_run_payload,
    get_run_payload,
    init_db,
    list_runs,
    save_document,
    save_questions,
)
from pdf_processor import PDFValidationError, validate_and_extract_pdf
from question_generator import generate_questions
from validator import validate_questions


def run_pipeline(
    pdf_path: str | Path,
    question_count: int = 0,
    seed: int = 42,
    extra_export_path: Path | None = None,
    sync_godot: bool = True,
) -> dict[str, Any]:
    init_db()
    extraction = validate_and_extract_pdf(pdf_path)

    doc_id = save_document(
        filename=extraction.filename,
        sha256=extraction.sha256,
        page_count=extraction.page_count,
        extracted_text=extraction.text,
    )

    raw_questions, mode, model_used = generate_questions(
        extracted_text=extraction.text,
        count=question_count,
        seed=seed,
    )

    valid_questions, rejected_questions = validate_questions(
        raw_questions,
        source_text=extraction.text,
    )

    if not valid_questions:
        raise ValueError(
            "All generated questions failed content validation against the extracted PDF text."
        )

    latest_export = EXPORT_DIR / "questions.json"
    resolved_requested = len(raw_questions) if question_count <= 0 else question_count
    run_id = create_run(
        document_id=doc_id,
        seed=seed,
        model_used=model_used,
        mode=mode,
        requested_count=resolved_requested,
        validated_count=len(valid_questions),
        rejected_count=len(rejected_questions),
        export_path=str(latest_export),
    )

    save_questions(run_id, valid_questions, is_valid=True)
    if rejected_questions:
        save_questions(run_id, rejected_questions, is_valid=False)

    payload = get_run_payload(run_id)
    assert payload is not None

    targets = [latest_export, EXPORT_DIR / f"run_{run_id}.json"]
    if extra_export_path is not None:
        targets.append(extra_export_path)
    if sync_godot and GODOT_DATA_PATH.parent.exists():
        targets.append(GODOT_DATA_PATH)

    payload["exported_files"] = export_run_json(payload, targets)
    return payload


class KnowBoundRequestHandler(BaseHTTPRequestHandler):
    server_version = "KnowBoundHTTP/1.0"

    def _send_json(self, status: int, body: Any) -> None:
        raw = json.dumps(body, indent=2, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        if path == "/health":
            key = get_api_key()
            self._send_json(
                HTTPStatus.OK,
                {
                    "status": "ok",
                    "ai_key_configured": not is_placeholder_key(key),
                    "mode": "offline_fallback" if is_placeholder_key(key) else "ai",
                },
            )
            return

        if path == "/api/questions/latest":
            payload = get_latest_run_payload()
            if payload is None:
                self._send_json(
                    HTTPStatus.NOT_FOUND,
                    {"error": "NO_RUNS", "message": "No processed PDF runs found yet."},
                )
                return
            self._send_json(HTTPStatus.OK, payload)
            return

        if path == "/api/runs":
            self._send_json(HTTPStatus.OK, {"runs": list_runs()})
            return

        if path.startswith("/api/runs/"):
            run_str = path.split("/")[-1]
            if not run_str.isdigit():
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "INVALID_RUN_ID"})
                return
            payload = get_run_payload(int(run_str))
            if payload is None:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "RUN_NOT_FOUND"})
                return
            self._send_json(HTTPStatus.OK, payload)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "path": path})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path.rstrip("/") != "/api/process":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND"})
            return

        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {"error": "EMPTY_BODY", "message": "Request body is empty."},
            )
            return

        body_bytes = self.rfile.read(content_length)
        content_type = self.headers.get("Content-Type", "")

        try:
            if "multipart/form-data" in content_type:
                raw_msg = (
                    f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("latin-1")
                    + body_bytes
                )
                msg = BytesParser(policy=email_policy).parsebytes(raw_msg)
                pdf_bytes: bytes | None = None
                filename = "upload.pdf"
                q_count = 0
                seed = 42

                for part in msg.iter_parts():
                    name = part.get_param("name", header="content-disposition")
                    if name == "file":
                        pdf_bytes = part.get_payload(decode=True)
                        filename = part.get_filename() or filename
                    elif name == "question_count":
                        q_count = int(part.get_content().strip())
                    elif name == "seed":
                        seed = int(part.get_content().strip())

                if pdf_bytes is None:
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": "MISSING_FILE", "message": "Multipart form must include 'file'."},
                    )
                    return

                with tempfile.TemporaryDirectory() as tmpdir:
                    tmp_pdf = Path(tmpdir) / Path(filename).name
                    tmp_pdf.write_bytes(pdf_bytes)
                    payload = run_pipeline(tmp_pdf, question_count=q_count, seed=seed)
                    self._send_json(HTTPStatus.OK, payload)
                    return
            else:
                data = json.loads(body_bytes.decode("utf-8"))
                pdf_path = data.get("pdf_path")
                if not pdf_path:
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": "MISSING_PDF_PATH", "message": "Provide 'pdf_path' in JSON body."},
                    )
                    return
                q_count = int(data.get("question_count", 0))
                seed = int(data.get("seed", 42))
                payload = run_pipeline(pdf_path, question_count=q_count, seed=seed)
                self._send_json(HTTPStatus.OK, payload)
                return

        except PDFValidationError as exc:
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {"error": exc.code, "message": exc.message},
            )
        except Exception as exc:
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "PIPELINE_ERROR", "message": str(exc)},
            )


def serve(host: str = SERVER_HOST, port: int = SERVER_PORT) -> None:
    init_db()
    server = ThreadingHTTPServer((host, port), KnowBoundRequestHandler)
    key_status = "PLACEHOLDER (offline fallback active)" if is_placeholder_key() else "CONFIGURED (AI active)"
    print(f"KnowBound HTTP Service listening on http://{host}:{port}")
    print(f"AI API Key Status: {key_status}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down KnowBound HTTP Service.")
        server.server_close()


def main() -> int:
    parser = argparse.ArgumentParser(description="KnowBound Backend CLI & HTTP Server")
    parser.add_argument("--pdf", type=str, help="Path to a PDF file to process into questions JSON")
    parser.add_argument("--count", type=int, default=0, help="Number of questions (0 = Auto scale to PDF)")
    parser.add_argument("--seed", type=int, default=42, help="Seed passed into generation & dungeon JSON")
    parser.add_argument("--out", type=str, default=None, help="Optional extra JSON export path")
    parser.add_argument("--serve", action="store_true", help="Run the local HTTP service")
    parser.add_argument("--host", type=str, default=SERVER_HOST)
    parser.add_argument("--port", type=int, default=SERVER_PORT)
    args = parser.parse_args()

    if args.serve:
        serve(args.host, args.port)
        return 0

    if not args.pdf:
        parser.print_help()
        return 1

    try:
        payload = run_pipeline(
            pdf_path=args.pdf,
            question_count=args.count,
            seed=args.seed,
            extra_export_path=Path(args.out) if args.out else None,
        )
    except PDFValidationError as exc:
        print(f"[PDF Validation Failed] {exc.code}: {exc.message}", file=sys.stderr)
        return 2

    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''

BACKEND_TESTS_PY = r'''
"""
Self-contained unit tests for the KnowBound Python backend.
Run with: python3 -m unittest test_pipeline.py -v
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import unittest

import config
from create_sample_pdf import generate_sample_pdf
import db
from pdf_processor import PDFValidationError, validate_and_extract_pdf
from question_generator import generate_questions
from validator import validate_questions


class KnowBoundBackendTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self.tmp.name)
        self.sample_pdf = generate_sample_pdf(self.tmp_dir / "valid_notes.pdf")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_rejects_non_pdf_extension(self) -> None:
        txt = self.tmp_dir / "notes.txt"
        txt.write_text("Hello world", encoding="utf-8")
        with self.assertRaises(PDFValidationError) as ctx:
            validate_and_extract_pdf(txt)
        self.assertEqual(ctx.exception.code, "INVALID_EXTENSION")

    def test_rejects_corrupted_pdf(self) -> None:
        bad = self.tmp_dir / "corrupt.pdf"
        bad.write_bytes(b"%PDF-1.4\nbroken stream without eof")
        with self.assertRaises(PDFValidationError) as ctx:
            validate_and_extract_pdf(bad)
        self.assertEqual(ctx.exception.code, "CORRUPTED_PDF")

    def test_rejects_password_protected_pdf(self) -> None:
        enc = self.tmp_dir / "locked.pdf"
        enc.write_bytes(
            b"%PDF-1.4\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
            b"trailer << /Root 1 0 R /Encrypt 3 0 R >>\n%%EOF"
        )
        with self.assertRaises(PDFValidationError) as ctx:
            validate_and_extract_pdf(enc)
        self.assertEqual(ctx.exception.code, "PASSWORD_PROTECTED")

    def test_rejects_image_only_scanned_pdf(self) -> None:
        img_pdf = self.tmp_dir / "scan.pdf"
        img_pdf.write_bytes(
            b"%PDF-1.4\n"
            b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
            b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
            b"3 0 obj << /Type /Page /Parent 2 0 R >> endobj\n"
            b"4 0 obj << /Subtype /Image /Length 4 >>\nstream\n1234\nendstream\nendobj\n"
            b"trailer << /Root 1 0 R >>\n%%EOF"
        )
        with self.assertRaises(PDFValidationError) as ctx:
            validate_and_extract_pdf(img_pdf)
        self.assertEqual(ctx.exception.code, "IMAGE_ONLY_SCANNED")

    def test_extracts_valid_pdf_and_generates_validated_questions(self) -> None:
        extracted = validate_and_extract_pdf(self.sample_pdf)
        self.assertEqual(extracted.page_count, 2)
        self.assertIn("Operating System", extracted.text)
        self.assertIn("Virtual Memory", extracted.text)

        os.environ["GEMINI_API_KEY"] = config.AI_API_KEY_PLACEHOLDER
        self.assertTrue(config.is_placeholder_key())

        raw_qs, mode, _ = generate_questions(extracted.text, count=5, seed=101)
        self.assertEqual(mode, "offline_fallback")
        self.assertEqual(len(raw_qs), 5)

        valid, rejected = validate_questions(raw_qs, extracted.text)
        self.assertEqual(len(valid), 5)
        types = {q["type"] for q in valid}
        self.assertTrue(types.issubset({"multiple_choice", "enumeration", "identification"}))
        room_types = [q["room_type"] for q in valid]
        self.assertEqual(room_types[-1], "boss_chamber")
        self.assertEqual(
            set(room_types[:4]),
            {"monster_arena", "treasure_chamber", "ancient_trial", "archers_trial"},
        )

        # Verify different seeds produce randomized challenge room orderings
        raw_qs_alt, _, _ = generate_questions(extracted.text, count=8, seed=202)
        alt_types = [q["room_type"] for q in raw_qs_alt]
        raw_qs_other, _, _ = generate_questions(extracted.text, count=8, seed=909)
        other_types = [q["room_type"] for q in raw_qs_other]
        self.assertEqual(alt_types[-1], "boss_chamber")
        self.assertNotEqual(alt_types, other_types)

        # Verify count=0 (Auto) scales question count dynamically based on PDF text length
        short_text = (
            "Chapter 1: Basics\n"
            "An Algorithm is a finite sequence of well-defined instructions.\n"
            "Core traits include clarity, finiteness, and determinism."
        )
        short_qs, _, _ = generate_questions(short_text, count=0, seed=42)
        long_text = (extracted.text + "\n") * 3
        long_qs, _, _ = generate_questions(long_text, count=0, seed=42)
        self.assertLess(len(short_qs), len(long_qs))

        db_file = self.tmp_dir / "test.db"
        doc_id = db.save_document(
            extracted.filename, extracted.sha256, extracted.page_count, extracted.text, db_file
        )
        run_id = db.create_run(
            doc_id, 101, "deterministic-fallback", mode, 5, len(valid), len(rejected), "out.json", db_file
        )
        db.save_questions(run_id, valid, is_valid=True, db_path=db_file)
        payload = db.get_run_payload(run_id, db_file)
        self.assertIsNotNone(payload)
        self.assertEqual(payload["dungeon_config"]["question_count"], len(valid))
        self.assertTrue("boss_rounds" in payload["questions"][-1])
        json.dumps(payload)

    def test_validator_rejects_ungrounded_or_broken_questions(self) -> None:
        source = "Photosynthesis converts light energy into chemical energy inside chloroplasts."
        bad_qs = [
            {
                "type": "multiple_choice",
                "topic": "Biology",
                "prompt": "Where does photosynthesis occur?",
                "choices": ["Chloroplasts", "Mitochondria", "Ribosomes", "Nucleus"],
                "answer": "NotInChoices",
                "explanation": "Bad answer key.",
                "source_excerpt": source,
            },
            {
                "type": "identification",
                "topic": "Astronomy",
                "prompt": "Identify the largest moon of Saturn.",
                "choices": [],
                "answer": "Titan",
                "explanation": "Irrelevant to source.",
                "source_excerpt": "Saturn has moons.",
            },
        ]
        valid, rejected = validate_questions(bad_qs, source)
        self.assertEqual(len(valid), 0)
        self.assertEqual(len(rejected), 2)


if __name__ == "__main__":
    unittest.main()
'''

# ==============================================================================
# 2. GODOT 4.6 PROJECT FILES (Editable Node-Based .tscn + GDScript)
# ==============================================================================

GODOT_PROJECT_FILE = r"""
; Engine configuration file.
; Best edited using the Godot 4.6 Editor UI, or inspectable directly here.

config_version=5

[application]

config/name="KnowBound"
config/description="3D Third-Person Educational Roguelike Dungeon generated from uploaded PDF Q&A JSON."
run/main_scene="res://scenes/Main.tscn"
config/features=PackedStringArray("4.6", "Forward Plus")
config/icon="res://icon.svg"

[display]

window/size/viewport_width=1280
window/size/viewport_height=720

[input]

move_forward={
"deadzone": 0.2,
"events": [Object(InputEventKey,"resource_local_to_scene":false,"resource_name":"","device":-1,"window_id":0,"alt_pressed":false,"shift_pressed":false,"ctrl_pressed":false,"meta_pressed":false,"pressed":false,"keycode":0,"physical_keycode":87,"key_label":0,"unicode":119,"location":0,"echo":false,"script":null)
, Object(InputEventKey,"resource_local_to_scene":false,"resource_name":"","device":-1,"window_id":0,"alt_pressed":false,"shift_pressed":false,"ctrl_pressed":false,"meta_pressed":false,"pressed":false,"keycode":0,"physical_keycode":4194320,"key_label":0,"unicode":0,"location":0,"echo":false,"script":null)
]
}
move_backward={
"deadzone": 0.2,
"events": [Object(InputEventKey,"resource_local_to_scene":false,"resource_name":"","device":-1,"window_id":0,"alt_pressed":false,"shift_pressed":false,"ctrl_pressed":false,"meta_pressed":false,"pressed":false,"keycode":0,"physical_keycode":83,"key_label":0,"unicode":115,"location":0,"echo":false,"script":null)
, Object(InputEventKey,"resource_local_to_scene":false,"resource_name":"","device":-1,"window_id":0,"alt_pressed":false,"shift_pressed":false,"ctrl_pressed":false,"meta_pressed":false,"pressed":false,"keycode":0,"physical_keycode":4194322,"key_label":0,"unicode":0,"location":0,"echo":false,"script":null)
]
}
move_left={
"deadzone": 0.2,
"events": [Object(InputEventKey,"resource_local_to_scene":false,"resource_name":"","device":-1,"window_id":0,"alt_pressed":false,"shift_pressed":false,"ctrl_pressed":false,"meta_pressed":false,"pressed":false,"keycode":0,"physical_keycode":65,"key_label":0,"unicode":97,"location":0,"echo":false,"script":null)
, Object(InputEventKey,"resource_local_to_scene":false,"resource_name":"","device":-1,"window_id":0,"alt_pressed":false,"shift_pressed":false,"ctrl_pressed":false,"meta_pressed":false,"pressed":false,"keycode":0,"physical_keycode":4194319,"key_label":0,"unicode":0,"location":0,"echo":false,"script":null)
]
}
move_right={
"deadzone": 0.2,
"events": [Object(InputEventKey,"resource_local_to_scene":false,"resource_name":"","device":-1,"window_id":0,"alt_pressed":false,"shift_pressed":false,"ctrl_pressed":false,"meta_pressed":false,"pressed":false,"keycode":0,"physical_keycode":68,"key_label":0,"unicode":100,"location":0,"echo":false,"script":null)
, Object(InputEventKey,"resource_local_to_scene":false,"resource_name":"","device":-1,"window_id":0,"alt_pressed":false,"shift_pressed":false,"ctrl_pressed":false,"meta_pressed":false,"pressed":false,"keycode":0,"physical_keycode":4194321,"key_label":0,"unicode":0,"location":0,"echo":false,"script":null)
]
}
interact={
"deadzone": 0.2,
"events": [Object(InputEventKey,"resource_local_to_scene":false,"resource_name":"","device":-1,"window_id":0,"alt_pressed":false,"shift_pressed":false,"ctrl_pressed":false,"meta_pressed":false,"pressed":false,"keycode":0,"physical_keycode":69,"key_label":0,"unicode":101,"location":0,"echo":false,"script":null)
]
}
attack_or_shoot={
"deadzone": 0.2,
"events": [Object(InputEventKey,"resource_local_to_scene":false,"resource_name":"","device":-1,"window_id":0,"alt_pressed":false,"shift_pressed":false,"ctrl_pressed":false,"meta_pressed":false,"pressed":false,"keycode":0,"physical_keycode":70,"key_label":0,"unicode":102,"location":0,"echo":false,"script":null)
]
}
jump={
"deadzone": 0.2,
"events": [Object(InputEventKey,"resource_local_to_scene":false,"resource_name":"","device":-1,"window_id":0,"alt_pressed":false,"shift_pressed":false,"ctrl_pressed":false,"meta_pressed":false,"pressed":false,"keycode":0,"physical_keycode":32,"key_label":0,"unicode":32,"location":0,"echo":false,"script":null)
]
}
"""

GODOT_ICON_SVG = r"""
<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
  <rect width="128" height="128" rx="20" fill="#1e293b"/>
  <rect x="20" y="20" width="88" height="88" rx="12" fill="none" stroke="#38bdf8" stroke-width="6"/>
  <path d="M44 40v48M44 64l28-24M56 54l24 34" stroke="#f8fafc" stroke-width="10" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
</svg>
"""

GODOT_SAMPLE_QUESTIONS_JSON = r"""
{
  "schema_version": "1.0",
  "run_id": 1,
  "seed": 42,
  "generated_at": "2026-01-01T00:00:00+00:00",
  "mode": "offline_fallback",
  "model": "placeholder-content",
  "source_document": {
    "filename": "placeholder_study_guide.pdf",
    "sha256": "placeholder-seed-sha256",
    "page_count": 2,
    "char_count": 640
  },
  "dungeon_config": {
    "question_count": 5,
    "recommended_challenge_rooms": 4,
    "has_boss_room": true,
    "total_rooms": 6
  },
  "validation_summary": {
    "requested": 5,
    "validated": 5,
    "rejected": 0
  },
  "questions": [
    {
      "id": "q_1_1",
      "index": 0,
      "type": "multiple_choice",
      "room_type": "monster_arena",
      "topic": "Operating Systems",
      "prompt": "Match the Fallen Monster's Core: Core component that manages memory, CPU scheduling, and I/O",
      "match_prompt": "Core component controlling memory allocation, CPU scheduling, and I/O",
      "match_pairs": [
        {"term": "Kernel", "clue": "Core component controlling memory allocation, CPU scheduling, and I/O"},
        {"term": "Compiler", "clue": "Translates high-level code into machine instructions"},
        {"term": "Browser", "clue": "Renders HTML documents and web pages"}
      ],
      "choices": ["Kernel", "Compiler", "Browser"],
      "answer": "Kernel",
      "explanation": "The Kernel is the core OS component directly managing hardware and CPU scheduling.",
      "source_excerpt": "The Kernel is the core component of an operating system that directly controls memory allocation, CPU scheduling, and device input/output.",
      "relevance_score": 0.96
    },
    {
      "id": "q_1_2",
      "index": 1,
      "type": "multiple_choice",
      "room_type": "treasure_chamber",
      "topic": "System Software",
      "prompt": "Which system software manages computer hardware and provides common services for programs?",
      "choices": [
        "Operating System",
        "Spreadsheet",
        "Text Editor",
        "Image Viewer"
      ],
      "answer": "Operating System",
      "explanation": "An Operating System coordinates hardware resources and common services for applications.",
      "source_excerpt": "An Operating System is system software that manages computer hardware and software resources.",
      "relevance_score": 0.94
    },
    {
      "id": "q_1_3",
      "index": 2,
      "type": "enumeration",
      "room_type": "ancient_trial",
      "topic": "OS Architecture",
      "prompt": "Step on the runes in order: 1st OS Pillar -> 2nd OS Pillar -> 3rd OS Pillar",
      "choices": [
        "File Systems",
        "Process Mgmt",
        "Memory Mgmt"
      ],
      "sequence_steps": [
        "Process Mgmt",
        "Memory Mgmt",
        "File Systems"
      ],
      "answer": [
        "Process Mgmt",
        "Memory Mgmt",
        "File Systems"
      ],
      "explanation": "Primary operating system functions proceed from Process Management to Memory Management to File Systems.",
      "source_excerpt": "Primary operating system functions include process management, memory management, file system organization, and device driver coordination.",
      "relevance_score": 0.93
    },
    {
      "id": "q_1_4",
      "index": 3,
      "type": "multiple_choice",
      "room_type": "archers_trial",
      "topic": "CPU Scheduling",
      "prompt": "Hit the target naming the procedure that saves one running process state and restores another:",
      "choices": [
        "Context Switch",
        "Static Linking",
        "Disk Partition",
        "Cache Miss"
      ],
      "answer": "Context Switch",
      "explanation": "Context Switching saves the active process state and restores the next process state on the CPU.",
      "source_excerpt": "Context Switching is the procedure of saving the state of a running process and restoring the saved state of another process on the CPU.",
      "relevance_score": 0.95
    },
    {
      "id": "q_1_5",
      "index": 4,
      "type": "multiple_choice",
      "room_type": "boss_chamber",
      "topic": "Memory & Scheduling",
      "prompt": "Boss Phase 1: Which technique maps program virtual addresses into physical RAM addresses?",
      "choices": [
        "Virtual Memory",
        "Polling Loop",
        "Defragmenter",
        "Bus Arbiter"
      ],
      "answer": "Virtual Memory",
      "boss_rounds": [
        {
          "prompt": "Boss Strike 1: Which technique maps program virtual addresses into physical RAM addresses?",
          "choices": ["Virtual Memory", "Polling Loop", "Defragmenter", "Bus Arbiter"],
          "answer": "Virtual Memory",
          "explanation": "Virtual Memory maps virtual program addresses into physical addresses in main memory."
        },
        {
          "prompt": "Boss Strike 2: Which scheduling algorithm allocates equal CPU time slices cyclically?",
          "choices": ["Round Robin", "Deadlock", "Thrashing", "Spooling"],
          "answer": "Round Robin",
          "explanation": "Round Robin assigns fixed time slices to processes in a cyclic queue."
        },
        {
          "prompt": "Boss Strike 3: Which OS component acts as the direct bridge to hardware allocation?",
          "choices": ["Kernel", "Calculator", "Compiler", "Debugger"],
          "answer": "Kernel",
          "explanation": "The Kernel sits at the center of the OS to manage CPU, memory, and device I/O."
        }
      ],
      "explanation": "Virtual Memory maps virtual addresses into physical main memory addresses.",
      "source_excerpt": "Virtual Memory is a memory management capability that maps virtual addresses used by a program into physical addresses in main computer memory.",
      "relevance_score": 0.95
    }
  ]
}
"""

# ------------------------------------------------------------------------------
# Godot 4.6 .tscn Scenes (100% Node-Based & Editable)
# ------------------------------------------------------------------------------

TSCN_ARROW_PROJECTILE = r"""
[gd_scene load_steps=6 format=3]

[ext_resource type="Script" path="res://scripts/ArrowProjectile.gd" id="1_arrow_script"]

[sub_resource type="SphereShape3D" id="SphereShape3D_tip"]
radius = 0.22

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_shaft"]
albedo_color = Color(0.28, 0.92, 0.72, 1)
emission_enabled = true
emission = Color(0.18, 0.78, 0.56, 1)

[sub_resource type="CylinderMesh" id="CylinderMesh_shaft"]
material = SubResource("StandardMaterial3D_shaft")
top_radius = 0.04
bottom_radius = 0.04
height = 0.85

[sub_resource type="BoxMesh" id="BoxMesh_fletch"]
size = Vector3(0.16, 0.16, 0.18)

[node name="ArrowProjectile" type="Area3D"]
script = ExtResource("1_arrow_script")

[node name="CollisionShape3D" type="CollisionShape3D" parent="."]
shape = SubResource("SphereShape3D_tip")

[node name="ShaftMesh" type="MeshInstance3D" parent="."]
transform = Transform3D(1, 0, 0, 0, -4.37114e-08, 1, 0, -1, -4.37114e-08, 0, 0, 0)
mesh = SubResource("CylinderMesh_shaft")

[node name="FletchMesh" type="MeshInstance3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0.36)
mesh = SubResource("BoxMesh_fletch")
"""

TSCN_PLAYER = r"""
[gd_scene load_steps=8 format=3]

[ext_resource type="Script" path="res://scripts/PlayerController.gd" id="1_player_script"]
[ext_resource type="PackedScene" path="res://scenes/ArrowProjectile.tscn" id="2_arrow_scene"]

[sub_resource type="CapsuleShape3D" id="CapsuleShape3D_body"]
radius = 0.4
height = 1.8

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_player"]
albedo_color = Color(0.22, 0.58, 0.92, 1)

[sub_resource type="CapsuleMesh" id="CapsuleMesh_placeholder"]
material = SubResource("StandardMaterial3D_player")
radius = 0.4
height = 1.8

[sub_resource type="BoxMesh" id="BoxMesh_visor"]
size = Vector3(0.42, 0.16, 0.2)

[sub_resource type="SphereShape3D" id="SphereShape3D_interact"]
radius = 2.6

[node name="Player" type="CharacterBody3D" groups=["player"]]
script = ExtResource("1_player_script")
arrow_scene = ExtResource("2_arrow_scene")

[node name="CollisionShape3D" type="CollisionShape3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.9, 0)
shape = SubResource("CapsuleShape3D_body")

[node name="VisualPlaceholder" type="Node3D" parent="."]
editor_description = "Swap children of VisualPlaceholder (or assign custom_character_model in Inspector) to replace this CapsuleMesh placeholder with your final 3D character rig."

[node name="BodyCapsule" type="MeshInstance3D" parent="VisualPlaceholder"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.9, 0)
mesh = SubResource("CapsuleMesh_placeholder")

[node name="FacingVisor" type="MeshInstance3D" parent="VisualPlaceholder"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.38, -0.35)
mesh = SubResource("BoxMesh_visor")

[node name="CarrySocket" type="Marker3D" parent="VisualPlaceholder"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.95, -0.55)

[node name="BowMuzzle" type="Marker3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.4, -0.65)

[node name="CameraPivot" type="Node3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.55, 0)

[node name="SpringArm3D" type="SpringArm3D" parent="CameraPivot"]
spring_length = 4.6
margin = 0.25

[node name="Camera3D" type="Camera3D" parent="CameraPivot/SpringArm3D"]
current = true
fov = 65.0

[node name="InteractionArea" type="Area3D" parent="."]

[node name="InteractionShape" type="CollisionShape3D" parent="InteractionArea"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.9, 0)
shape = SubResource("SphereShape3D_interact")
"""

TSCN_ROOM_BASE = r"""
[gd_scene load_steps=3 format=3]

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_floor"]
albedo_color = Color(0.24, 0.26, 0.31, 1)

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_wall"]
albedo_color = Color(0.36, 0.39, 0.45, 1)

[node name="RoomBase" type="Node3D" groups=["dungeon_room"]]

[node name="Geometry" type="Node3D" parent="."]

[node name="Floor" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, -0.25, 0)
use_collision = true
size = Vector3(20, 0.5, 20)
material = SubResource("StandardMaterial3D_floor")

[node name="WallNorthLeft" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -6, 2.25, -9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_wall")

[node name="WallNorthRight" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 6, 2.25, -9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_wall")

[node name="LintelNorth" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 3.8, -9.7)
use_collision = true
size = Vector3(4, 1.4, 0.6)
material = SubResource("StandardMaterial3D_wall")

[node name="WallSouthLeft" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -6, 2.25, 9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_wall")

[node name="WallSouthRight" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 6, 2.25, 9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_wall")

[node name="LintelSouth" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 3.8, 9.7)
use_collision = true
size = Vector3(4, 1.4, 0.6)
material = SubResource("StandardMaterial3D_wall")

[node name="WallEast" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 2.25, 0)
use_collision = true
size = Vector3(0.6, 4.5, 20)
material = SubResource("StandardMaterial3D_wall")

[node name="WallWest" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 2.25, 0)
use_collision = true
size = Vector3(0.6, 4.5, 20)
material = SubResource("StandardMaterial3D_wall")

[node name="Connectors" type="Node3D" parent="."]

[node name="EntrySocket" type="Marker3D" parent="Connectors"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 10)

[node name="ExitSocket" type="Marker3D" parent="Connectors"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, -10)

[node name="SpawnPoint" type="Marker3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.25, 6)

[node name="RoomLight" type="OmniLight3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 5.0, 0)
light_energy = 2.4
omni_range = 22.0
"""

TSCN_START_ROOM = r"""
[gd_scene load_steps=5 format=3]

[ext_resource type="Script" path="res://scripts/DungeonRoom.gd" id="1_room_script"]

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_start_floor"]
albedo_color = Color(0.18, 0.25, 0.34, 1)

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_start_wall"]
albedo_color = Color(0.3, 0.36, 0.45, 1)

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_pedestal"]
albedo_color = Color(0.18, 0.65, 0.8, 1)

[node name="StartRoom" type="Node3D" groups=["dungeon_room"]]
script = ExtResource("1_room_script")
room_kind = "start"

[node name="Geometry" type="Node3D" parent="."]

[node name="Floor" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, -0.25, 0)
use_collision = true
size = Vector3(20, 0.5, 20)
material = SubResource("StandardMaterial3D_start_floor")

[node name="WallNorthLeft" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -6, 2.25, -9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_start_wall")

[node name="WallNorthRight" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 6, 2.25, -9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_start_wall")

[node name="LintelNorth" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 3.8, -9.7)
use_collision = true
size = Vector3(4, 1.4, 0.6)
material = SubResource("StandardMaterial3D_start_wall")

[node name="WallSouthLeft" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -6, 2.25, 9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_start_wall")

[node name="WallSouthRight" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 6, 2.25, 9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_start_wall")

[node name="LintelSouth" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 3.8, 9.7)
use_collision = true
size = Vector3(4, 1.4, 0.6)
material = SubResource("StandardMaterial3D_start_wall")

[node name="WallEastTop" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 2.25, -6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_start_wall")

[node name="WallEastBottom" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 2.25, 6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_start_wall")

[node name="LintelEast" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 3.8, 0)
use_collision = true
size = Vector3(0.6, 1.4, 4)
material = SubResource("StandardMaterial3D_start_wall")

[node name="WallWestTop" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 2.25, -6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_start_wall")

[node name="WallWestBottom" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 2.25, 6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_start_wall")

[node name="LintelWest" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 3.8, 0)
use_collision = true
size = Vector3(0.6, 1.4, 4)
material = SubResource("StandardMaterial3D_start_wall")

[node name="DoorSeals" type="Node3D" parent="."]

[node name="SealNorth" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.55, -9.7)
use_collision = true
size = Vector3(4, 3.1, 0.5)
material = SubResource("StandardMaterial3D_start_wall")

[node name="SealSouth" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.55, 9.7)
use_collision = true
size = Vector3(4, 3.1, 0.5)
material = SubResource("StandardMaterial3D_start_wall")

[node name="SealEast" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 1.55, 0)
use_collision = true
size = Vector3(0.5, 3.1, 4)
material = SubResource("StandardMaterial3D_start_wall")

[node name="SealWest" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 1.55, 0)
use_collision = true
size = Vector3(0.5, 3.1, 4)
material = SubResource("StandardMaterial3D_start_wall")

[node name="LorePedestal" type="CSGBox3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -4.5, 0.6, -2.5)
use_collision = true
size = Vector3(1.3, 1.2, 1.3)
material = SubResource("StandardMaterial3D_pedestal")

[node name="TitleLabel" type="Label3D" parent="LorePedestal"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.4, 0)
billboard = 1
text = "KNOWBOUND SANCTUARY\nEnter the open doorway to begin your trials."
font_size = 36

[node name="Connectors" type="Node3D" parent="."]

[node name="EntrySocket" type="Marker3D" parent="Connectors"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 10)

[node name="ExitSocket" type="Marker3D" parent="Connectors"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, -10)

[node name="SpawnPoint" type="Marker3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.25, 4.5)

[node name="RoomLight" type="OmniLight3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 5.2, 0)
light_color = Color(0.82, 0.94, 1, 1)
light_energy = 2.8
omni_range = 24.0
"""

TSCN_MONSTER_ARENA_ROOM = r"""
[gd_scene load_steps=19 format=3]

[ext_resource type="Script" path="res://scripts/MonsterArenaRoom.gd" id="1_script"]

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_arena_floor"]
albedo_color = Color(0.22, 0.16, 0.16, 1)

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_arena_wall"]
albedo_color = Color(0.32, 0.23, 0.22, 1)

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_arena_ring"]
albedo_color = Color(0.55, 0.2, 0.16, 1)

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_gate"]
albedo_color = Color(0.82, 0.25, 0.2, 0.85)
transparency = 1

[sub_resource type="CapsuleShape3D" id="CapsuleShape3D_monster"]
radius = 0.5
height = 2.0

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_monster"]
albedo_color = Color(0.88, 0.28, 0.18, 1)

[sub_resource type="CapsuleMesh" id="CapsuleMesh_monster"]
material = SubResource("StandardMaterial3D_monster")
radius = 0.5
height = 2.0

[sub_resource type="BoxMesh" id="BoxMesh_monster_crest"]
size = Vector3(0.65, 0.22, 0.25)

[sub_resource type="SphereShape3D" id="SphereShape3D_monster_zone"]
radius = 2.4

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_orb"]
albedo_color = Color(0.98, 0.78, 0.2, 1)
emission_enabled = true
emission = Color(0.92, 0.65, 0.12, 1)

[sub_resource type="SphereMesh" id="SphereMesh_orb"]
material = SubResource("StandardMaterial3D_orb")
radius = 0.35
height = 0.7

[sub_resource type="SphereShape3D" id="SphereShape3D_orb_zone"]
radius = 2.0

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_hole"]
albedo_color = Color(0.32, 0.36, 0.44, 1)

[sub_resource type="CylinderMesh" id="CylinderMesh_hole"]
material = SubResource("StandardMaterial3D_hole")
top_radius = 0.9
bottom_radius = 1.05
height = 0.35

[sub_resource type="SphereShape3D" id="SphereShape3D_hole_zone"]
radius = 2.0

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_telegraph"]
albedo_color = Color(0.98, 0.22, 0.52, 0.45)
emission_enabled = true
emission = Color(0.98, 0.78, 0.14, 1)
transparency = 1

[sub_resource type="CylinderMesh" id="CylinderMesh_telegraph"]
material = SubResource("StandardMaterial3D_telegraph")
top_radius = 3.5
bottom_radius = 3.6
height = 0.06

[node name="MonsterArenaRoom" type="Node3D" groups=["dungeon_room"]]
script = ExtResource("1_script")
room_kind = "monster_arena"

[node name="Geometry" type="Node3D" parent="."]

[node name="Floor" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, -0.25, 0)
use_collision = true
size = Vector3(20, 0.5, 20)
material = SubResource("StandardMaterial3D_arena_floor")

[node name="ArenaRing" type="CSGCylinder3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.04, 0.8)
radius = 4.6
height = 0.08
sides = 24
material = SubResource("StandardMaterial3D_arena_ring")

[node name="WallNorthLeft" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -6, 2.25, -9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_arena_wall")

[node name="WallNorthRight" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 6, 2.25, -9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_arena_wall")

[node name="LintelNorth" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 3.8, -9.7)
use_collision = true
size = Vector3(4, 1.4, 0.6)
material = SubResource("StandardMaterial3D_arena_wall")

[node name="WallSouthLeft" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -6, 2.25, 9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_arena_wall")

[node name="WallSouthRight" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 6, 2.25, 9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_arena_wall")

[node name="LintelSouth" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 3.8, 9.7)
use_collision = true
size = Vector3(4, 1.4, 0.6)
material = SubResource("StandardMaterial3D_arena_wall")

[node name="WallEastTop" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 2.25, -6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_arena_wall")

[node name="WallEastBottom" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 2.25, 6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_arena_wall")

[node name="LintelEast" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 3.8, 0)
use_collision = true
size = Vector3(0.6, 1.4, 4)
material = SubResource("StandardMaterial3D_arena_wall")

[node name="WallWestTop" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 2.25, -6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_arena_wall")

[node name="WallWestBottom" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 2.25, 6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_arena_wall")

[node name="LintelWest" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 3.8, 0)
use_collision = true
size = Vector3(0.6, 1.4, 4)
material = SubResource("StandardMaterial3D_arena_wall")

[node name="DoorSeals" type="Node3D" parent="."]

[node name="SealNorth" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.55, -9.7)
use_collision = true
size = Vector3(4, 3.1, 0.5)
material = SubResource("StandardMaterial3D_arena_wall")

[node name="SealSouth" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.55, 9.7)
use_collision = true
size = Vector3(4, 3.1, 0.5)
material = SubResource("StandardMaterial3D_arena_wall")

[node name="SealEast" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 1.55, 0)
use_collision = true
size = Vector3(0.5, 3.1, 4)
material = SubResource("StandardMaterial3D_arena_wall")

[node name="SealWest" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 1.55, 0)
use_collision = true
size = Vector3(0.5, 3.1, 4)
material = SubResource("StandardMaterial3D_arena_wall")

[node name="ExitLockGate" type="CSGBox3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.55, -9.35)
use_collision = true
size = Vector3(4, 3.1, 0.3)
material = SubResource("StandardMaterial3D_gate")

[node name="ClueBanner" type="Label3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 3.6, -5.6)
billboard = 1
text = "ROOM 1 · MONSTER ARENA\nDefeat the monster and place its orb in the matching hole."
font_size = 36

[node name="ArenaMonster" type="CharacterBody3D" parent="." groups=["arena_monster", "room_interactable"]]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0.8)

[node name="CollisionShape3D" type="CollisionShape3D" parent="ArenaMonster"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.0, 0)
shape = SubResource("CapsuleShape3D_monster")

[node name="VisualPlaceholder" type="Node3D" parent="ArenaMonster"]
editor_description = "Animated FNF sprite is attached automatically at runtime, or assign custom_guardian_model on MonsterArenaRoom.gd to replace it with a custom 3D rig."

[node name="MonsterCapsule" type="MeshInstance3D" parent="ArenaMonster/VisualPlaceholder"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.0, 0)
mesh = SubResource("CapsuleMesh_monster")

[node name="MonsterHorns" type="MeshInstance3D" parent="ArenaMonster/VisualPlaceholder"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 2.05, 0)
mesh = SubResource("BoxMesh_monster_crest")

[node name="TelegraphRing" type="MeshInstance3D" parent="ArenaMonster"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.08, 0)
visible = false
mesh = SubResource("CylinderMesh_telegraph")

[node name="HitZone" type="Area3D" parent="ArenaMonster" groups=["arena_monster_hitbox"]]

[node name="HitShape" type="CollisionShape3D" parent="ArenaMonster/HitZone"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.0, 0)
shape = SubResource("SphereShape3D_monster_zone")

[node name="MonsterLabel" type="Label3D" parent="ArenaMonster"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 2.85, 0)
billboard = 1
text = "Arena Beast · HP 150/150\n[Left Click / F] Strike · [Shift] Dodge"
font_size = 38

[node name="DroppedOrb" type="Area3D" parent="." groups=["collectible_orb", "room_interactable"]]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.8, 0.8)
visible = false
monitoring = false

[node name="OrbMesh" type="MeshInstance3D" parent="DroppedOrb"]
mesh = SubResource("SphereMesh_orb")

[node name="OrbShape" type="CollisionShape3D" parent="DroppedOrb"]
shape = SubResource("SphereShape3D_orb_zone")

[node name="OrbLabel" type="Label3D" parent="DroppedOrb"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.1, 0)
billboard = 1
text = "Knowledge Orb\n[E] Pick Up"
font_size = 34

[node name="AnswerHoles" type="Node3D" parent="."]

[node name="Hole0" type="Area3D" parent="AnswerHoles" groups=["answer_hole", "room_interactable"]]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -4.6, 0.18, -5.2)

[node name="HoleMesh" type="MeshInstance3D" parent="AnswerHoles/Hole0"]
mesh = SubResource("CylinderMesh_hole")

[node name="HoleShape" type="CollisionShape3D" parent="AnswerHoles/Hole0"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.8, 0)
shape = SubResource("SphereShape3D_hole_zone")

[node name="HoleLabel" type="Label3D" parent="AnswerHoles/Hole0"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.6, 0)
billboard = 1
text = "Hole A"
font_size = 36

[node name="Hole1" type="Area3D" parent="AnswerHoles" groups=["answer_hole", "room_interactable"]]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.18, -5.2)

[node name="HoleMesh" type="MeshInstance3D" parent="AnswerHoles/Hole1"]
mesh = SubResource("CylinderMesh_hole")

[node name="HoleShape" type="CollisionShape3D" parent="AnswerHoles/Hole1"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.8, 0)
shape = SubResource("SphereShape3D_hole_zone")

[node name="HoleLabel" type="Label3D" parent="AnswerHoles/Hole1"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.6, 0)
billboard = 1
text = "Hole B"
font_size = 36

[node name="Hole2" type="Area3D" parent="AnswerHoles" groups=["answer_hole", "room_interactable"]]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 4.6, 0.18, -5.2)

[node name="HoleMesh" type="MeshInstance3D" parent="AnswerHoles/Hole2"]
mesh = SubResource("CylinderMesh_hole")

[node name="HoleShape" type="CollisionShape3D" parent="AnswerHoles/Hole2"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.8, 0)
shape = SubResource("SphereShape3D_hole_zone")

[node name="HoleLabel" type="Label3D" parent="AnswerHoles/Hole2"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.6, 0)
billboard = 1
text = "Hole C"
font_size = 36

[node name="Connectors" type="Node3D" parent="."]

[node name="EntrySocket" type="Marker3D" parent="Connectors"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 10)

[node name="ExitSocket" type="Marker3D" parent="Connectors"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, -10)

[node name="SpawnPoint" type="Marker3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.25, 6.2)

[node name="RoomLight" type="OmniLight3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 5.4, 0)
light_color = Color(1, 0.72, 0.45, 1)
light_energy = 2.8
omni_range = 24.0
"""

TSCN_TREASURE_CHAMBER_ROOM = r"""
[gd_scene load_steps=12 format=3]

[ext_resource type="Script" path="res://scripts/TreasureChamberRoom.gd" id="1_script"]

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_treas_floor"]
albedo_color = Color(0.24, 0.21, 0.14, 1)

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_treas_wall"]
albedo_color = Color(0.36, 0.31, 0.22, 1)

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_gold"]
albedo_color = Color(0.92, 0.74, 0.22, 1)

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_wood"]
albedo_color = Color(0.45, 0.26, 0.14, 1)

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_gate"]
albedo_color = Color(0.82, 0.25, 0.2, 0.85)
transparency = 1

[sub_resource type="BoxMesh" id="BoxMesh_lectern"]
material = SubResource("StandardMaterial3D_gold")
size = Vector3(1.6, 1.1, 0.9)

[sub_resource type="BoxMesh" id="BoxMesh_chest_base"]
material = SubResource("StandardMaterial3D_wood")
size = Vector3(1.5, 0.75, 1.0)

[sub_resource type="BoxMesh" id="BoxMesh_chest_lid"]
material = SubResource("StandardMaterial3D_gold")
size = Vector3(1.54, 0.32, 1.04)

[sub_resource type="BoxShape3D" id="BoxShape3D_chest_body"]
size = Vector3(1.55, 1.1, 1.05)

[sub_resource type="SphereShape3D" id="SphereShape3D_chest_zone"]
radius = 2.1

[node name="TreasureChamberRoom" type="Node3D" groups=["dungeon_room"]]
script = ExtResource("1_script")
room_kind = "treasure_chamber"

[node name="Geometry" type="Node3D" parent="."]

[node name="Floor" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, -0.25, 0)
use_collision = true
size = Vector3(20, 0.5, 20)
material = SubResource("StandardMaterial3D_treas_floor")

[node name="WallNorthLeft" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -6, 2.25, -9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_treas_wall")

[node name="WallNorthRight" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 6, 2.25, -9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_treas_wall")

[node name="LintelNorth" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 3.8, -9.7)
use_collision = true
size = Vector3(4, 1.4, 0.6)
material = SubResource("StandardMaterial3D_treas_wall")

[node name="WallSouthLeft" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -6, 2.25, 9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_treas_wall")

[node name="WallSouthRight" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 6, 2.25, 9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_treas_wall")

[node name="LintelSouth" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 3.8, 9.7)
use_collision = true
size = Vector3(4, 1.4, 0.6)
material = SubResource("StandardMaterial3D_treas_wall")

[node name="WallEastTop" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 2.25, -6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_treas_wall")

[node name="WallEastBottom" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 2.25, 6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_treas_wall")

[node name="LintelEast" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 3.8, 0)
use_collision = true
size = Vector3(0.6, 1.4, 4)
material = SubResource("StandardMaterial3D_treas_wall")

[node name="WallWestTop" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 2.25, -6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_treas_wall")

[node name="WallWestBottom" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 2.25, 6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_treas_wall")

[node name="LintelWest" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 3.8, 0)
use_collision = true
size = Vector3(0.6, 1.4, 4)
material = SubResource("StandardMaterial3D_treas_wall")

[node name="DoorSeals" type="Node3D" parent="."]

[node name="SealNorth" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.55, -9.7)
use_collision = true
size = Vector3(4, 3.1, 0.5)
material = SubResource("StandardMaterial3D_treas_wall")

[node name="SealSouth" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.55, 9.7)
use_collision = true
size = Vector3(4, 3.1, 0.5)
material = SubResource("StandardMaterial3D_treas_wall")

[node name="SealEast" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 1.55, 0)
use_collision = true
size = Vector3(0.5, 3.1, 4)
material = SubResource("StandardMaterial3D_treas_wall")

[node name="SealWest" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 1.55, 0)
use_collision = true
size = Vector3(0.5, 3.1, 4)
material = SubResource("StandardMaterial3D_treas_wall")

[node name="ExitLockGate" type="CSGBox3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.55, -9.35)
use_collision = true
size = Vector3(4, 3.1, 0.3)
material = SubResource("StandardMaterial3D_gate")

[node name="QuestionLectern" type="MeshInstance3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.55, 0.2)
mesh = SubResource("BoxMesh_lectern")

[node name="QuestionLabel" type="Label3D" parent="QuestionLectern"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.9, 0)
billboard = 1
text = "ROOM 2 · TREASURE CHAMBER\nOpen the chest containing the correct answer!"
font_size = 36

[node name="Chests" type="Node3D" parent="."]

[node name="Chest0" type="StaticBody3D" parent="Chests" groups=["treasure_chest", "room_interactable"]]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -5.6, 0, -4.4)

[node name="CollisionShape3D" type="CollisionShape3D" parent="Chests/Chest0"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.55, 0)
shape = SubResource("BoxShape3D_chest_body")

[node name="BaseMesh" type="MeshInstance3D" parent="Chests/Chest0"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.375, 0)
mesh = SubResource("BoxMesh_chest_base")

[node name="LidPivot" type="Node3D" parent="Chests/Chest0"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.75, -0.5)

[node name="LidMesh" type="MeshInstance3D" parent="Chests/Chest0/LidPivot"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.16, 0.5)
mesh = SubResource("BoxMesh_chest_lid")

[node name="InteractZone" type="Area3D" parent="Chests/Chest0"]

[node name="ZoneShape" type="CollisionShape3D" parent="Chests/Chest0/InteractZone"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.6, 0)
shape = SubResource("SphereShape3D_chest_zone")

[node name="ChoiceLabel" type="Label3D" parent="Chests/Chest0"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.75, 0)
billboard = 1
text = "Chest 1\n[E] Open"
font_size = 34

[node name="Chest1" type="StaticBody3D" parent="Chests" groups=["treasure_chest", "room_interactable"]]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -2.0, 0, -5.2)

[node name="CollisionShape3D" type="CollisionShape3D" parent="Chests/Chest1"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.55, 0)
shape = SubResource("BoxShape3D_chest_body")

[node name="BaseMesh" type="MeshInstance3D" parent="Chests/Chest1"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.375, 0)
mesh = SubResource("BoxMesh_chest_base")

[node name="LidPivot" type="Node3D" parent="Chests/Chest1"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.75, -0.5)

[node name="LidMesh" type="MeshInstance3D" parent="Chests/Chest1/LidPivot"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.16, 0.5)
mesh = SubResource("BoxMesh_chest_lid")

[node name="InteractZone" type="Area3D" parent="Chests/Chest1"]

[node name="ZoneShape" type="CollisionShape3D" parent="Chests/Chest1/InteractZone"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.6, 0)
shape = SubResource("SphereShape3D_chest_zone")

[node name="ChoiceLabel" type="Label3D" parent="Chests/Chest1"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.75, 0)
billboard = 1
text = "Chest 2\n[E] Open"
font_size = 34

[node name="Chest2" type="StaticBody3D" parent="Chests" groups=["treasure_chest", "room_interactable"]]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 2.0, 0, -5.2)

[node name="CollisionShape3D" type="CollisionShape3D" parent="Chests/Chest2"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.55, 0)
shape = SubResource("BoxShape3D_chest_body")

[node name="BaseMesh" type="MeshInstance3D" parent="Chests/Chest2"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.375, 0)
mesh = SubResource("BoxMesh_chest_base")

[node name="LidPivot" type="Node3D" parent="Chests/Chest2"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.75, -0.5)

[node name="LidMesh" type="MeshInstance3D" parent="Chests/Chest2/LidPivot"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.16, 0.5)
mesh = SubResource("BoxMesh_chest_lid")

[node name="InteractZone" type="Area3D" parent="Chests/Chest2"]

[node name="ZoneShape" type="CollisionShape3D" parent="Chests/Chest2/InteractZone"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.6, 0)
shape = SubResource("SphereShape3D_chest_zone")

[node name="ChoiceLabel" type="Label3D" parent="Chests/Chest2"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.75, 0)
billboard = 1
text = "Chest 3\n[E] Open"
font_size = 34

[node name="Chest3" type="StaticBody3D" parent="Chests" groups=["treasure_chest", "room_interactable"]]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 5.6, 0, -4.4)

[node name="CollisionShape3D" type="CollisionShape3D" parent="Chests/Chest3"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.55, 0)
shape = SubResource("BoxShape3D_chest_body")

[node name="BaseMesh" type="MeshInstance3D" parent="Chests/Chest3"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.375, 0)
mesh = SubResource("BoxMesh_chest_base")

[node name="LidPivot" type="Node3D" parent="Chests/Chest3"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.75, -0.5)

[node name="LidMesh" type="MeshInstance3D" parent="Chests/Chest3/LidPivot"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.16, 0.5)
mesh = SubResource("BoxMesh_chest_lid")

[node name="InteractZone" type="Area3D" parent="Chests/Chest3"]

[node name="ZoneShape" type="CollisionShape3D" parent="Chests/Chest3/InteractZone"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.6, 0)
shape = SubResource("SphereShape3D_chest_zone")

[node name="ChoiceLabel" type="Label3D" parent="Chests/Chest3"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.75, 0)
billboard = 1
text = "Chest 4\n[E] Open"
font_size = 34

[node name="Connectors" type="Node3D" parent="."]

[node name="EntrySocket" type="Marker3D" parent="Connectors"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 10)

[node name="ExitSocket" type="Marker3D" parent="Connectors"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, -10)

[node name="SpawnPoint" type="Marker3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.25, 6.2)

[node name="RoomLight" type="OmniLight3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 5.4, 0)
light_color = Color(1, 0.86, 0.45, 1)
light_energy = 2.9
omni_range = 24.0
"""

TSCN_ANCIENT_TRIAL_ROOM = r"""
[gd_scene load_steps=10 format=3]

[ext_resource type="Script" path="res://scripts/AncientTrialRoom.gd" id="1_script"]

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_anc_floor"]
albedo_color = Color(0.14, 0.22, 0.2, 1)

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_anc_wall"]
albedo_color = Color(0.22, 0.32, 0.3, 1)

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_anc_rune"]
albedo_color = Color(0.18, 0.72, 0.62, 1)

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_gate"]
albedo_color = Color(0.82, 0.25, 0.2, 0.85)
transparency = 1

[sub_resource type="BoxMesh" id="BoxMesh_altar"]
material = SubResource("StandardMaterial3D_anc_rune")
size = Vector3(2.2, 1.1, 1.0)

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_plate_idle"]
albedo_color = Color(0.28, 0.42, 0.48, 1)

[sub_resource type="BoxMesh" id="BoxMesh_plate"]
material = SubResource("StandardMaterial3D_plate_idle")
size = Vector3(2.4, 0.22, 2.4)

[sub_resource type="BoxShape3D" id="BoxShape3D_plate_zone"]
size = Vector3(2.2, 1.4, 2.2)

[node name="AncientTrialRoom" type="Node3D" groups=["dungeon_room"]]
script = ExtResource("1_script")
room_kind = "ancient_trial"

[node name="Geometry" type="Node3D" parent="."]

[node name="Floor" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, -0.25, 0)
use_collision = true
size = Vector3(20, 0.5, 20)
material = SubResource("StandardMaterial3D_anc_floor")

[node name="RunePillarW" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -7.2, 2.2, -5.8)
use_collision = true
size = Vector3(1.1, 4.4, 1.1)
material = SubResource("StandardMaterial3D_anc_rune")

[node name="RunePillarE" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 7.2, 2.2, -5.8)
use_collision = true
size = Vector3(1.1, 4.4, 1.1)
material = SubResource("StandardMaterial3D_anc_rune")

[node name="WallNorthLeft" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -6, 2.25, -9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_anc_wall")

[node name="WallNorthRight" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 6, 2.25, -9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_anc_wall")

[node name="LintelNorth" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 3.8, -9.7)
use_collision = true
size = Vector3(4, 1.4, 0.6)
material = SubResource("StandardMaterial3D_anc_wall")

[node name="WallSouthLeft" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -6, 2.25, 9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_anc_wall")

[node name="WallSouthRight" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 6, 2.25, 9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_anc_wall")

[node name="LintelSouth" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 3.8, 9.7)
use_collision = true
size = Vector3(4, 1.4, 0.6)
material = SubResource("StandardMaterial3D_anc_wall")

[node name="WallEastTop" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 2.25, -6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_anc_wall")

[node name="WallEastBottom" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 2.25, 6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_anc_wall")

[node name="LintelEast" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 3.8, 0)
use_collision = true
size = Vector3(0.6, 1.4, 4)
material = SubResource("StandardMaterial3D_anc_wall")

[node name="WallWestTop" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 2.25, -6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_anc_wall")

[node name="WallWestBottom" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 2.25, 6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_anc_wall")

[node name="LintelWest" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 3.8, 0)
use_collision = true
size = Vector3(0.6, 1.4, 4)
material = SubResource("StandardMaterial3D_anc_wall")

[node name="DoorSeals" type="Node3D" parent="."]

[node name="SealNorth" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.55, -9.7)
use_collision = true
size = Vector3(4, 3.1, 0.5)
material = SubResource("StandardMaterial3D_anc_wall")

[node name="SealSouth" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.55, 9.7)
use_collision = true
size = Vector3(4, 3.1, 0.5)
material = SubResource("StandardMaterial3D_anc_wall")

[node name="SealEast" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 1.55, 0)
use_collision = true
size = Vector3(0.5, 3.1, 4)
material = SubResource("StandardMaterial3D_anc_wall")

[node name="SealWest" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 1.55, 0)
use_collision = true
size = Vector3(0.5, 3.1, 4)
material = SubResource("StandardMaterial3D_anc_wall")

[node name="ExitLockGate" type="CSGBox3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.55, -9.35)
use_collision = true
size = Vector3(4, 3.1, 0.3)
material = SubResource("StandardMaterial3D_gate")

[node name="RuneAltar" type="MeshInstance3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.55, -5.8)
mesh = SubResource("BoxMesh_altar")

[node name="SequenceLabel" type="Label3D" parent="RuneAltar"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 2.2, 0)
billboard = 1
text = "ROOM 3 · ANCIENT TRIAL\nStep on the pressure plates in the exact order!"
font_size = 36

[node name="PressurePlates" type="Node3D" parent="."]

[node name="Plate0" type="Area3D" parent="PressurePlates" groups=["pressure_plate"]]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -5.4, 0.11, -1.8)

[node name="PlateMesh" type="MeshInstance3D" parent="PressurePlates/Plate0"]
mesh = SubResource("BoxMesh_plate")

[node name="PlateZone" type="CollisionShape3D" parent="PressurePlates/Plate0"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.7, 0)
shape = SubResource("BoxShape3D_plate_zone")

[node name="PlateLabel" type="Label3D" parent="PressurePlates/Plate0"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.35, 0)
billboard = 1
text = "Rune 1"
font_size = 34

[node name="Plate1" type="Area3D" parent="PressurePlates" groups=["pressure_plate"]]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -1.8, 0.11, -1.8)

[node name="PlateMesh" type="MeshInstance3D" parent="PressurePlates/Plate1"]
mesh = SubResource("BoxMesh_plate")

[node name="PlateZone" type="CollisionShape3D" parent="PressurePlates/Plate1"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.7, 0)
shape = SubResource("BoxShape3D_plate_zone")

[node name="PlateLabel" type="Label3D" parent="PressurePlates/Plate1"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.35, 0)
billboard = 1
text = "Rune 2"
font_size = 34

[node name="Plate2" type="Area3D" parent="PressurePlates" groups=["pressure_plate"]]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 1.8, 0.11, -1.8)

[node name="PlateMesh" type="MeshInstance3D" parent="PressurePlates/Plate2"]
mesh = SubResource("BoxMesh_plate")

[node name="PlateZone" type="CollisionShape3D" parent="PressurePlates/Plate2"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.7, 0)
shape = SubResource("BoxShape3D_plate_zone")

[node name="PlateLabel" type="Label3D" parent="PressurePlates/Plate2"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.35, 0)
billboard = 1
text = "Rune 3"
font_size = 34

[node name="Plate3" type="Area3D" parent="PressurePlates" groups=["pressure_plate"]]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 5.4, 0.11, -1.8)

[node name="PlateMesh" type="MeshInstance3D" parent="PressurePlates/Plate3"]
mesh = SubResource("BoxMesh_plate")

[node name="PlateZone" type="CollisionShape3D" parent="PressurePlates/Plate3"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.7, 0)
shape = SubResource("BoxShape3D_plate_zone")

[node name="PlateLabel" type="Label3D" parent="PressurePlates/Plate3"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.35, 0)
billboard = 1
text = "Rune 4"
font_size = 34

[node name="Connectors" type="Node3D" parent="."]

[node name="EntrySocket" type="Marker3D" parent="Connectors"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 10)

[node name="ExitSocket" type="Marker3D" parent="Connectors"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, -10)

[node name="SpawnPoint" type="Marker3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.25, 6.2)

[node name="RoomLight" type="OmniLight3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 5.4, 0)
light_color = Color(0.45, 0.95, 0.8, 1)
light_energy = 2.8
omni_range = 24.0
"""

TSCN_ARCHERS_TRIAL_ROOM = r"""
[gd_scene load_steps=11 format=3]

[ext_resource type="Script" path="res://scripts/ArchersTrialRoom.gd" id="1_script"]

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_arch_floor"]
albedo_color = Color(0.16, 0.18, 0.28, 1)

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_arch_wall"]
albedo_color = Color(0.24, 0.27, 0.4, 1)

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_arch_wood"]
albedo_color = Color(0.45, 0.3, 0.18, 1)

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_gate"]
albedo_color = Color(0.82, 0.25, 0.2, 0.85)
transparency = 1

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_target_ring"]
albedo_color = Color(0.92, 0.94, 0.96, 1)

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_target_core"]
albedo_color = Color(0.9, 0.22, 0.24, 1)

[sub_resource type="CylinderMesh" id="CylinderMesh_target_board"]
material = SubResource("StandardMaterial3D_target_ring")
top_radius = 0.95
bottom_radius = 0.95
height = 0.18

[sub_resource type="CylinderMesh" id="CylinderMesh_target_core"]
material = SubResource("StandardMaterial3D_target_core")
top_radius = 0.42
bottom_radius = 0.42
height = 0.22

[sub_resource type="SphereShape3D" id="SphereShape3D_target_zone"]
radius = 1.15

[node name="ArchersTrialRoom" type="Node3D" groups=["dungeon_room"]]
script = ExtResource("1_script")
room_kind = "archers_trial"

[node name="Geometry" type="Node3D" parent="."]

[node name="Floor" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, -0.25, 0)
use_collision = true
size = Vector3(20, 0.5, 20)
material = SubResource("StandardMaterial3D_arch_floor")

[node name="ShootingBarrier" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.45, 0.6)
use_collision = true
size = Vector3(11.5, 0.9, 0.6)
material = SubResource("StandardMaterial3D_arch_wood")

[node name="WallNorthLeft" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -6, 2.25, -9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_arch_wall")

[node name="WallNorthRight" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 6, 2.25, -9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_arch_wall")

[node name="LintelNorth" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 3.8, -9.7)
use_collision = true
size = Vector3(4, 1.4, 0.6)
material = SubResource("StandardMaterial3D_arch_wall")

[node name="WallSouthLeft" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -6, 2.25, 9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_arch_wall")

[node name="WallSouthRight" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 6, 2.25, 9.7)
use_collision = true
size = Vector3(8, 4.5, 0.6)
material = SubResource("StandardMaterial3D_arch_wall")

[node name="LintelSouth" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 3.8, 9.7)
use_collision = true
size = Vector3(4, 1.4, 0.6)
material = SubResource("StandardMaterial3D_arch_wall")

[node name="WallEastTop" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 2.25, -6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_arch_wall")

[node name="WallEastBottom" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 2.25, 6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_arch_wall")

[node name="LintelEast" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 3.8, 0)
use_collision = true
size = Vector3(0.6, 1.4, 4)
material = SubResource("StandardMaterial3D_arch_wall")

[node name="WallWestTop" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 2.25, -6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_arch_wall")

[node name="WallWestBottom" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 2.25, 6)
use_collision = true
size = Vector3(0.6, 4.5, 8)
material = SubResource("StandardMaterial3D_arch_wall")

[node name="LintelWest" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 3.8, 0)
use_collision = true
size = Vector3(0.6, 1.4, 4)
material = SubResource("StandardMaterial3D_arch_wall")

[node name="DoorSeals" type="Node3D" parent="."]

[node name="SealNorth" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.55, -9.7)
use_collision = true
size = Vector3(4, 3.1, 0.5)
material = SubResource("StandardMaterial3D_arch_wall")

[node name="SealSouth" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.55, 9.7)
use_collision = true
size = Vector3(4, 3.1, 0.5)
material = SubResource("StandardMaterial3D_arch_wall")

[node name="SealEast" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 1.55, 0)
use_collision = true
size = Vector3(0.5, 3.1, 4)
material = SubResource("StandardMaterial3D_arch_wall")

[node name="SealWest" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 1.55, 0)
use_collision = true
size = Vector3(0.5, 3.1, 4)
material = SubResource("StandardMaterial3D_arch_wall")

[node name="ExitLockGate" type="CSGBox3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.55, -9.35)
use_collision = true
size = Vector3(4, 3.1, 0.3)
material = SubResource("StandardMaterial3D_gate")

[node name="RangeBanner" type="Label3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 4.1, -6.5)
billboard = 1
text = "ROOM 4 · ARCHER'S TRIAL\nAim with Mouse and press [F] or Left Click to shoot the correct target!"
font_size = 36

[node name="Targets" type="Node3D" parent="."]

[node name="Target0" type="Area3D" parent="Targets" groups=["archery_target", "room_interactable"]]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -6.0, 2.2, -5.6)

[node name="TargetBoard" type="MeshInstance3D" parent="Targets/Target0"]
transform = Transform3D(1, 0, 0, 0, -4.37114e-08, -1, 0, 1, -4.37114e-08, 0, 0, 0)
mesh = SubResource("CylinderMesh_target_board")

[node name="BullseyeMesh" type="MeshInstance3D" parent="Targets/Target0"]
transform = Transform3D(1, 0, 0, 0, -4.37114e-08, -1, 0, 1, -4.37114e-08, 0, 0, 0.02)
mesh = SubResource("CylinderMesh_target_core")

[node name="TargetShape" type="CollisionShape3D" parent="Targets/Target0"]
shape = SubResource("SphereShape3D_target_zone")

[node name="TargetLabel" type="Label3D" parent="Targets/Target0"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.45, 0)
billboard = 1
text = "Target 1"
font_size = 34

[node name="Target1" type="Area3D" parent="Targets" groups=["archery_target", "room_interactable"]]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -2.0, 2.2, -5.6)

[node name="TargetBoard" type="MeshInstance3D" parent="Targets/Target1"]
transform = Transform3D(1, 0, 0, 0, -4.37114e-08, -1, 0, 1, -4.37114e-08, 0, 0, 0)
mesh = SubResource("CylinderMesh_target_board")

[node name="BullseyeMesh" type="MeshInstance3D" parent="Targets/Target1"]
transform = Transform3D(1, 0, 0, 0, -4.37114e-08, -1, 0, 1, -4.37114e-08, 0, 0, 0.02)
mesh = SubResource("CylinderMesh_target_core")

[node name="TargetShape" type="CollisionShape3D" parent="Targets/Target1"]
shape = SubResource("SphereShape3D_target_zone")

[node name="TargetLabel" type="Label3D" parent="Targets/Target1"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.45, 0)
billboard = 1
text = "Target 2"
font_size = 34

[node name="Target2" type="Area3D" parent="Targets" groups=["archery_target", "room_interactable"]]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 2.0, 2.2, -5.6)

[node name="TargetBoard" type="MeshInstance3D" parent="Targets/Target2"]
transform = Transform3D(1, 0, 0, 0, -4.37114e-08, -1, 0, 1, -4.37114e-08, 0, 0, 0)
mesh = SubResource("CylinderMesh_target_board")

[node name="BullseyeMesh" type="MeshInstance3D" parent="Targets/Target2"]
transform = Transform3D(1, 0, 0, 0, -4.37114e-08, -1, 0, 1, -4.37114e-08, 0, 0, 0.02)
mesh = SubResource("CylinderMesh_target_core")

[node name="TargetShape" type="CollisionShape3D" parent="Targets/Target2"]
shape = SubResource("SphereShape3D_target_zone")

[node name="TargetLabel" type="Label3D" parent="Targets/Target2"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.45, 0)
billboard = 1
text = "Target 3"
font_size = 34

[node name="Target3" type="Area3D" parent="Targets" groups=["archery_target", "room_interactable"]]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 6.0, 2.2, -5.6)

[node name="TargetBoard" type="MeshInstance3D" parent="Targets/Target3"]
transform = Transform3D(1, 0, 0, 0, -4.37114e-08, -1, 0, 1, -4.37114e-08, 0, 0, 0)
mesh = SubResource("CylinderMesh_target_board")

[node name="BullseyeMesh" type="MeshInstance3D" parent="Targets/Target3"]
transform = Transform3D(1, 0, 0, 0, -4.37114e-08, -1, 0, 1, -4.37114e-08, 0, 0, 0.02)
mesh = SubResource("CylinderMesh_target_core")

[node name="TargetShape" type="CollisionShape3D" parent="Targets/Target3"]
shape = SubResource("SphereShape3D_target_zone")

[node name="TargetLabel" type="Label3D" parent="Targets/Target3"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.45, 0)
billboard = 1
text = "Target 4"
font_size = 34

[node name="Connectors" type="Node3D" parent="."]

[node name="EntrySocket" type="Marker3D" parent="Connectors"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 10)

[node name="ExitSocket" type="Marker3D" parent="Connectors"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, -10)

[node name="SpawnPoint" type="Marker3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.25, 6.2)

[node name="RoomLight" type="OmniLight3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 5.4, 0)
light_color = Color(0.62, 0.78, 1.0, 1)
light_energy = 2.9
omni_range = 24.0
"""

TSCN_BOSS_CHAMBER_ROOM = r"""
[gd_scene load_steps=12 format=3]

[ext_resource type="Script" path="res://scripts/BossChamberRoom.gd" id="1_script"]

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_boss_floor"]
albedo_color = Color(0.18, 0.12, 0.2, 1)

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_boss_wall"]
albedo_color = Color(0.28, 0.18, 0.3, 1)

[sub_resource type="CapsuleShape3D" id="CapsuleShape3D_boss"]
radius = 0.7
height = 2.7

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_boss_body"]
albedo_color = Color(0.82, 0.18, 0.32, 1)

[sub_resource type="CapsuleMesh" id="CapsuleMesh_boss"]
material = SubResource("StandardMaterial3D_boss_body")
radius = 0.7
height = 2.7

[sub_resource type="BoxMesh" id="BoxMesh_boss_crest"]
size = Vector3(0.95, 0.38, 0.95)

[sub_resource type="SphereShape3D" id="SphereShape3D_boss_zone"]
radius = 3.6

[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_portal"]
albedo_color = Color(0.2, 0.92, 0.65, 1)
emission_enabled = true
emission = Color(0.15, 0.82, 0.55, 1)

[sub_resource type="CylinderMesh" id="CylinderMesh_portal"]
material = SubResource("StandardMaterial3D_portal")
top_radius = 1.35
bottom_radius = 1.35
height = 0.22

[sub_resource type="CylinderShape3D" id="CylinderShape3D_portal"]
radius = 1.5
height = 2.6

[node name="BossChamberRoom" type="Node3D" groups=["dungeon_room"]]
script = ExtResource("1_script")
room_kind = "boss_chamber"

[node name="Geometry" type="Node3D" parent="."]

[node name="Floor" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, -0.25, 0)
use_collision = true
size = Vector3(20, 0.5, 20)
material = SubResource("StandardMaterial3D_boss_floor")

[node name="WallNorthLeft" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -6, 3, -9.7)
use_collision = true
size = Vector3(8, 6, 0.6)
material = SubResource("StandardMaterial3D_boss_wall")

[node name="WallNorthRight" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 6, 3, -9.7)
use_collision = true
size = Vector3(8, 6, 0.6)
material = SubResource("StandardMaterial3D_boss_wall")

[node name="LintelNorth" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 4.4, -9.7)
use_collision = true
size = Vector3(4, 3.2, 0.6)
material = SubResource("StandardMaterial3D_boss_wall")

[node name="WallSouthLeft" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -6, 3, 9.7)
use_collision = true
size = Vector3(8, 6, 0.6)
material = SubResource("StandardMaterial3D_boss_wall")

[node name="WallSouthRight" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 6, 3, 9.7)
use_collision = true
size = Vector3(8, 6, 0.6)
material = SubResource("StandardMaterial3D_boss_wall")

[node name="LintelSouth" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 4.4, 9.7)
use_collision = true
size = Vector3(4, 3.2, 0.6)
material = SubResource("StandardMaterial3D_boss_wall")

[node name="WallEastTop" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 3, -6)
use_collision = true
size = Vector3(0.6, 6, 8)
material = SubResource("StandardMaterial3D_boss_wall")

[node name="WallEastBottom" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 3, 6)
use_collision = true
size = Vector3(0.6, 6, 8)
material = SubResource("StandardMaterial3D_boss_wall")

[node name="LintelEast" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 4.4, 0)
use_collision = true
size = Vector3(0.6, 3.2, 4)
material = SubResource("StandardMaterial3D_boss_wall")

[node name="WallWestTop" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 3, -6)
use_collision = true
size = Vector3(0.6, 6, 8)
material = SubResource("StandardMaterial3D_boss_wall")

[node name="WallWestBottom" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 3, 6)
use_collision = true
size = Vector3(0.6, 6, 8)
material = SubResource("StandardMaterial3D_boss_wall")

[node name="LintelWest" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 4.4, 0)
use_collision = true
size = Vector3(0.6, 3.2, 4)
material = SubResource("StandardMaterial3D_boss_wall")

[node name="PillarNW" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -5.8, 3, -5.8)
use_collision = true
size = Vector3(1.3, 6, 1.3)
material = SubResource("StandardMaterial3D_boss_wall")

[node name="PillarNE" type="CSGBox3D" parent="Geometry"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 5.8, 3, -5.8)
use_collision = true
size = Vector3(1.3, 6, 1.3)
material = SubResource("StandardMaterial3D_boss_wall")

[node name="DoorSeals" type="Node3D" parent="."]

[node name="SealNorth" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.55, -9.7)
use_collision = true
size = Vector3(4, 3.1, 0.5)
material = SubResource("StandardMaterial3D_boss_wall")

[node name="SealSouth" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.55, 9.7)
use_collision = true
size = Vector3(4, 3.1, 0.5)
material = SubResource("StandardMaterial3D_boss_wall")

[node name="SealEast" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 9.7, 1.55, 0)
use_collision = true
size = Vector3(0.5, 3.1, 4)
material = SubResource("StandardMaterial3D_boss_wall")

[node name="SealWest" type="CSGBox3D" parent="DoorSeals"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -9.7, 1.55, 0)
use_collision = true
size = Vector3(0.5, 3.1, 4)
material = SubResource("StandardMaterial3D_boss_wall")

[node name="ChallengeGuardian" type="StaticBody3D" parent="." groups=["challenge_guardian", "boss_guardian", "room_interactable"]]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, -1.4)

[node name="CollisionShape3D" type="CollisionShape3D" parent="ChallengeGuardian"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.35, 0)
shape = SubResource("CapsuleShape3D_boss")

[node name="VisualPlaceholder" type="Node3D" parent="ChallengeGuardian"]
editor_description = "Replace children of VisualPlaceholder (or assign custom_guardian_model on BossChamberRoom.gd) to swap this CapsuleMesh boss placeholder for a custom 3D Boss rig."

[node name="BossCapsule" type="MeshInstance3D" parent="ChallengeGuardian/VisualPlaceholder"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.35, 0)
mesh = SubResource("CapsuleMesh_boss")

[node name="BossCrest" type="MeshInstance3D" parent="ChallengeGuardian/VisualPlaceholder"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 2.9, 0)
mesh = SubResource("BoxMesh_boss_crest")

[node name="InteractZone" type="Area3D" parent="ChallengeGuardian"]

[node name="InteractShape" type="CollisionShape3D" parent="ChallengeGuardian/InteractZone"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.35, 0)
shape = SubResource("SphereShape3D_boss_zone")

[node name="PromptLabel" type="Label3D" parent="ChallengeGuardian"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 3.6, 0)
billboard = 1
text = "ROOM 5 · GUARDIAN'S CHAMBER\nPress [E] to Challenge the Boss"
font_size = 40

[node name="ExitPortal" type="Area3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.11, -6.4)
visible = false
monitoring = false

[node name="PortalDisc" type="MeshInstance3D" parent="ExitPortal"]
mesh = SubResource("CylinderMesh_portal")

[node name="PortalShape" type="CollisionShape3D" parent="ExitPortal"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.3, 0)
shape = SubResource("CylinderShape3D_portal")

[node name="PortalLabel" type="Label3D" parent="ExitPortal"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 2.4, 0)
billboard = 1
text = "DUNGEON EXIT PORTAL\nWalk inside to Complete Run"
font_size = 36

[node name="Connectors" type="Node3D" parent="."]

[node name="EntrySocket" type="Marker3D" parent="Connectors"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 10)

[node name="ExitSocket" type="Marker3D" parent="Connectors"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, -10)

[node name="SpawnPoint" type="Marker3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.25, 6.4)

[node name="RoomLight" type="OmniLight3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 5.6, 0)
light_color = Color(0.98, 0.56, 0.72, 1)
light_energy = 3.0
omni_range = 24.0
"""

TSCN_MAIN_MENU = r"""
[gd_scene load_steps=2 format=3]

[ext_resource type="Script" path="res://scripts/MainMenuUI.gd" id="1_menu_ui"]

[node name="MainMenu" type="CanvasLayer"]
script = ExtResource("1_menu_ui")

[node name="Backdrop" type="ColorRect" parent="."]
anchors_preset = 15
anchor_right = 1.0
anchor_bottom = 1.0
grow_horizontal = 2
grow_vertical = 2
color = Color(0.18, 0.04, 0.36, 0.96)

[node name="CenterBox" type="CenterContainer" parent="."]
anchors_preset = 15
anchor_right = 1.0
anchor_bottom = 1.0
grow_horizontal = 2
grow_vertical = 2

[node name="MenuPanel" type="PanelContainer" parent="CenterBox"]
custom_minimum_size = Vector2(600, 390)
layout_mode = 2

[node name="Margin" type="MarginContainer" parent="CenterBox/MenuPanel"]
layout_mode = 2
theme_override_constants/margin_left = 32
theme_override_constants/margin_top = 28
theme_override_constants/margin_right = 32
theme_override_constants/margin_bottom = 28

[node name="RootVBox" type="VBoxContainer" parent="CenterBox/MenuPanel/Margin"]
layout_mode = 2
theme_override_constants/separation = 16

[node name="TitlePanel" type="VBoxContainer" parent="CenterBox/MenuPanel/Margin/RootVBox"]
layout_mode = 2
theme_override_constants/separation = 14

[node name="TitleLabel" type="Label" parent="CenterBox/MenuPanel/Margin/RootVBox/TitlePanel"]
layout_mode = 2
theme_override_font_sizes/font_size = 44
text = "KNOWBOUND"
horizontal_alignment = 1

[node name="SubtitleLabel" type="Label" parent="CenterBox/MenuPanel/Margin/RootVBox/TitlePanel"]
layout_mode = 2
text = "3D Funky Educational Roguelike Dungeon\nUpload a study PDF to procedurally forge your trial rooms!"
horizontal_alignment = 1
autowrap_mode = 3

[node name="PlayButton" type="Button" parent="CenterBox/MenuPanel/Margin/RootVBox/TitlePanel"]
custom_minimum_size = Vector2(0, 50)
layout_mode = 2
text = "PLAY (UPLOAD PDF)"

[node name="QuickPlaceholderButton" type="Button" parent="CenterBox/MenuPanel/Margin/RootVBox/TitlePanel"]
custom_minimum_size = Vector2(0, 44)
layout_mode = 2
text = "QUICK START (BUNDLED JSON)"

[node name="LoadAudioButton" type="Button" parent="CenterBox/MenuPanel/Margin/RootVBox/TitlePanel"]
custom_minimum_size = Vector2(0, 42)
layout_mode = 2
text = "LOAD PIXABAY MUSIC (.MP3 / .OGG / .WAV)"

[node name="AudioStatusLabel" type="Label" parent="CenterBox/MenuPanel/Margin/RootVBox/TitlePanel"]
layout_mode = 2
text = "Audio: Built-in FNF Synth + Pixabay Loader Ready"
horizontal_alignment = 1
autowrap_mode = 3

[node name="UploadPanel" type="VBoxContainer" parent="CenterBox/MenuPanel/Margin/RootVBox"]
visible = false
layout_mode = 2
theme_override_constants/separation = 12

[node name="UploadHeader" type="Label" parent="CenterBox/MenuPanel/Margin/RootVBox/UploadPanel"]
layout_mode = 2
theme_override_font_sizes/font_size = 26
text = "SELECT STUDY MATERIAL (PDF)"
horizontal_alignment = 1

[node name="UploadDesc" type="Label" parent="CenterBox/MenuPanel/Margin/RootVBox/UploadPanel"]
layout_mode = 2
text = "Click Upload File to open your file explorer. KnowBound randomly generates dungeon rooms scaled to the number of questions generated from your PDF."
horizontal_alignment = 1
autowrap_mode = 3

[node name="QuestionCountRow" type="HBoxContainer" parent="CenterBox/MenuPanel/Margin/RootVBox/UploadPanel"]
layout_mode = 2
theme_override_constants/separation = 10

[node name="QuestionCountLabel" type="Label" parent="CenterBox/MenuPanel/Margin/RootVBox/UploadPanel/QuestionCountRow"]
layout_mode = 2
text = "Questions / Rooms:"

[node name="QuestionCountSelect" type="OptionButton" parent="CenterBox/MenuPanel/Margin/RootVBox/UploadPanel/QuestionCountRow"]
layout_mode = 2
size_flags_horizontal = 3

[node name="UploadFileButton" type="Button" parent="CenterBox/MenuPanel/Margin/RootVBox/UploadPanel"]
custom_minimum_size = Vector2(0, 48)
layout_mode = 2
text = "UPLOAD FILE (OPEN FILE EXPLORER)"

[node name="SelectedFileLabel" type="Label" parent="CenterBox/MenuPanel/Margin/RootVBox/UploadPanel"]
layout_mode = 2
text = "No PDF selected yet."
horizontal_alignment = 1
autowrap_mode = 3

[node name="StatusLabel" type="Label" parent="CenterBox/MenuPanel/Margin/RootVBox/UploadPanel"]
layout_mode = 2
text = ""
horizontal_alignment = 1
autowrap_mode = 3

[node name="BackButton" type="Button" parent="CenterBox/MenuPanel/Margin/RootVBox/UploadPanel"]
layout_mode = 2
text = "BACK TO TITLE"

[node name="PdfFileDialog" type="FileDialog" parent="."]
title = "Select Study PDF"
initial_position = 2
size = Vector2i(760, 480)
ok_button_text = "Open & Generate Dungeon"
file_mode = 0
access = 2
filters = PackedStringArray("*.pdf ; PDF Study Documents")

[node name="AudioFileDialog" type="FileDialog" parent="."]
title = "Select Pixabay Audio Track"
initial_position = 2
size = Vector2i(760, 480)
ok_button_text = "Load Track"
file_mode = 0
access = 2
filters = PackedStringArray("*.mp3, *.ogg, *.wav ; Audio Files (Pixabay MP3/OGG/WAV)")
"""

TSCN_MAIN_HUD = r"""
[gd_scene format=3]

[node name="MainHUD" type="CanvasLayer"]
visible = false

[node name="TopLeftPanel" type="PanelContainer" parent="."]
offset_left = 18.0
offset_top = 18.0
offset_right = 470.0
offset_bottom = 164.0

[node name="Margin" type="MarginContainer" parent="TopLeftPanel"]
layout_mode = 2
theme_override_constants/margin_left = 14
theme_override_constants/margin_top = 12
theme_override_constants/margin_right = 14
theme_override_constants/margin_bottom = 12

[node name="VBox" type="VBoxContainer" parent="TopLeftPanel/Margin"]
layout_mode = 2
theme_override_constants/separation = 6

[node name="TitleLabel" type="Label" parent="TopLeftPanel/Margin/VBox"]
layout_mode = 2
text = "KnowBound · Dungeon Trial"

[node name="ProgressLabel" type="Label" parent="TopLeftPanel/Margin/VBox"]
layout_mode = 2
text = "Rooms Cleared: 0 / 0 · Seed: 42"

[node name="ProgressBar" type="ProgressBar" parent="TopLeftPanel/Margin/VBox"]
layout_mode = 2
max_value = 100.0
value = 0.0

[node name="StatsRow" type="HBoxContainer" parent="TopLeftPanel/Margin/VBox"]
layout_mode = 2
theme_override_constants/separation = 20

[node name="PlayerHPLabel" type="Label" parent="TopLeftPanel/Margin/VBox/StatsRow"]
layout_mode = 2
text = "HP: 100 / 100"

[node name="ScoreLabel" type="Label" parent="TopLeftPanel/Margin/VBox/StatsRow"]
layout_mode = 2
text = "Score: 0"

[node name="TopRightPanel" type="PanelContainer" parent="."]
anchors_preset = 1
anchor_left = 1.0
anchor_right = 1.0
offset_left = -290.0
offset_top = 18.0
offset_right = -18.0
offset_bottom = 192.0
grow_horizontal = 0

[node name="Margin" type="MarginContainer" parent="TopRightPanel"]
layout_mode = 2
theme_override_constants/margin_left = 12
theme_override_constants/margin_top = 10
theme_override_constants/margin_right = 12
theme_override_constants/margin_bottom = 10

[node name="VBox" type="VBoxContainer" parent="TopRightPanel/Margin"]
layout_mode = 2
theme_override_constants/separation = 6

[node name="FetchButton" type="Button" parent="TopRightPanel/Margin/VBox"]
layout_mode = 2
text = "Sync From Python Backend"

[node name="SeedButton" type="Button" parent="TopRightPanel/Margin/VBox"]
layout_mode = 2
text = "Regenerate New Seed"

[node name="MenuButton" type="Button" parent="TopRightPanel/Margin/VBox"]
layout_mode = 2
text = "Upload New PDF (Menu)"

[node name="MuteButton" type="Button" parent="TopRightPanel/Margin/VBox"]
layout_mode = 2
text = "Audio: ON [M]"

[node name="CrosshairCenter" type="CenterContainer" parent="."]
anchors_preset = 15
anchor_right = 1.0
anchor_bottom = 1.0
grow_horizontal = 2
grow_vertical = 2
mouse_filter = 2

[node name="CrosshairLabel" type="Label" parent="CrosshairCenter"]
layout_mode = 2
mouse_filter = 2
theme_override_font_sizes/font_size = 26
text = "+"

[node name="ToastBanner" type="PanelContainer" parent="."]
visible = false
anchors_preset = 5
anchor_left = 0.5
anchor_right = 0.5
offset_left = -330.0
offset_top = 24.0
offset_right = 330.0
offset_bottom = 86.0
grow_horizontal = 2

[node name="ToastLabel" type="Label" parent="ToastBanner"]
layout_mode = 2
text = "Trial Status"
horizontal_alignment = 1
vertical_alignment = 1
autowrap_mode = 3

[node name="BottomPromptLabel" type="Label" parent="."]
anchors_preset = 7
anchor_left = 0.5
anchor_top = 1.0
anchor_right = 0.5
anchor_bottom = 1.0
offset_left = -460.0
offset_top = -54.0
offset_right = 460.0
offset_bottom = -16.0
grow_horizontal = 2
grow_vertical = 0
text = "WASD: Move · Mouse: Aim · Left Click / F: Attack / Shoot · Space: Jump · Shift: Dash · E: Interact · M: Mute · Esc: Cursor"
horizontal_alignment = 1
"""

TSCN_CHALLENGE_MODAL = r"""
[gd_scene load_steps=2 format=3]

[ext_resource type="Script" path="res://scripts/QuizUI.gd" id="1_quiz_ui"]

[node name="ChallengeModal" type="CanvasLayer"]
visible = false
script = ExtResource("1_quiz_ui")

[node name="Backdrop" type="ColorRect" parent="."]
anchors_preset = 15
anchor_right = 1.0
anchor_bottom = 1.0
grow_horizontal = 2
grow_vertical = 2
color = Color(0.16, 0.04, 0.32, 0.86)

[node name="CenterBox" type="CenterContainer" parent="."]
anchors_preset = 15
anchor_right = 1.0
anchor_bottom = 1.0
grow_horizontal = 2
grow_vertical = 2

[node name="ModalPanel" type="PanelContainer" parent="CenterBox"]
custom_minimum_size = Vector2(680, 460)
layout_mode = 2

[node name="Margin" type="MarginContainer" parent="CenterBox/ModalPanel"]
layout_mode = 2
theme_override_constants/margin_left = 24
theme_override_constants/margin_top = 20
theme_override_constants/margin_right = 24
theme_override_constants/margin_bottom = 20

[node name="VBox" type="VBoxContainer" parent="CenterBox/ModalPanel/Margin"]
layout_mode = 2
theme_override_constants/separation = 12

[node name="HeaderLabel" type="Label" parent="CenterBox/ModalPanel/Margin/VBox"]
layout_mode = 2
text = "Guardian Boss Battle"

[node name="BossHPBox" type="VBoxContainer" parent="CenterBox/ModalPanel/Margin/VBox"]
visible = false
layout_mode = 2
theme_override_constants/separation = 4

[node name="BossHPLabel" type="Label" parent="CenterBox/ModalPanel/Margin/VBox/BossHPBox"]
layout_mode = 2
text = "Guardian Boss HP: 3 / 3"

[node name="BossHPBar" type="ProgressBar" parent="CenterBox/ModalPanel/Margin/VBox/BossHPBox"]
layout_mode = 2
max_value = 3.0
value = 3.0

[node name="PlayerBattleHPLabel" type="Label" parent="CenterBox/ModalPanel/Margin/VBox/BossHPBox"]
layout_mode = 2
text = "Player HP: 100 / 100"

[node name="PlayerBattleHPBar" type="ProgressBar" parent="CenterBox/ModalPanel/Margin/VBox/BossHPBox"]
layout_mode = 2
max_value = 100.0
value = 100.0

[node name="PromptLabel" type="Label" parent="CenterBox/ModalPanel/Margin/VBox"]
layout_mode = 2
text = "Question prompt loads here."
autowrap_mode = 3

[node name="ChoicesBox" type="VBoxContainer" parent="CenterBox/ModalPanel/Margin/VBox"]
layout_mode = 2
theme_override_constants/separation = 8

[node name="TextAnswerBox" type="VBoxContainer" parent="CenterBox/ModalPanel/Margin/VBox"]
visible = false
layout_mode = 2
theme_override_constants/separation = 8

[node name="HintLabel" type="Label" parent="CenterBox/ModalPanel/Margin/VBox/TextAnswerBox"]
layout_mode = 2
text = "Enter your answer (separate multiple items with commas for enumeration):"

[node name="AnswerInput" type="LineEdit" parent="CenterBox/ModalPanel/Margin/VBox/TextAnswerBox"]
layout_mode = 2
placeholder_text = "Type answer here..."

[node name="SubmitTextButton" type="Button" parent="CenterBox/ModalPanel/Margin/VBox/TextAnswerBox"]
layout_mode = 2
text = "Submit Answer"

[node name="FeedbackLabel" type="RichTextLabel" parent="CenterBox/ModalPanel/Margin/VBox"]
custom_minimum_size = Vector2(0, 72)
layout_mode = 2
text = ""
fit_content = true

[node name="ActionsRow" type="HBoxContainer" parent="CenterBox/ModalPanel/Margin/VBox"]
layout_mode = 2
theme_override_constants/separation = 12

[node name="RetryBossButton" type="Button" parent="CenterBox/ModalPanel/Margin/VBox/ActionsRow"]
visible = false
layout_mode = 2
text = "Retry Boss Encounter"

[node name="CloseButton" type="Button" parent="CenterBox/ModalPanel/Margin/VBox/ActionsRow"]
layout_mode = 2
text = "Close (Return to Room)"
"""

TSCN_MAIN = r"""
[gd_scene load_steps=19 format=3]

[ext_resource type="Script" path="res://scripts/GameManager.gd" id="1_game_manager"]
[ext_resource type="Script" path="res://scripts/ApiClient.gd" id="2_api_client"]
[ext_resource type="Script" path="res://scripts/DungeonGenerator.gd" id="3_dungeon_gen"]
[ext_resource type="Script" path="res://scripts/QuestionDataLoader.gd" id="4_q_loader"]
[ext_resource type="PackedScene" path="res://scenes/Player.tscn" id="5_player_scene"]
[ext_resource type="PackedScene" path="res://scenes/MainHUD.tscn" id="6_hud_scene"]
[ext_resource type="PackedScene" path="res://scenes/ChallengeModal.tscn" id="7_modal_scene"]
[ext_resource type="PackedScene" path="res://scenes/MainMenu.tscn" id="8_menu_scene"]
[ext_resource type="PackedScene" path="res://scenes/StartRoom.tscn" id="9_start_room"]
[ext_resource type="PackedScene" path="res://scenes/MonsterArenaRoom.tscn" id="10_monster_arena"]
[ext_resource type="PackedScene" path="res://scenes/TreasureChamberRoom.tscn" id="11_treasure_chamber"]
[ext_resource type="PackedScene" path="res://scenes/AncientTrialRoom.tscn" id="12_ancient_trial"]
[ext_resource type="PackedScene" path="res://scenes/ArchersTrialRoom.tscn" id="13_archers_trial"]
[ext_resource type="PackedScene" path="res://scenes/BossChamberRoom.tscn" id="14_boss_chamber"]
[ext_resource type="Script" path="res://scripts/AudioManager.gd" id="15_audio_manager"]

[sub_resource type="ProceduralSkyMaterial" id="ProceduralSkyMaterial_main"]
sky_top_color = Color(0.16, 0.04, 0.34, 1)
sky_horizon_color = Color(0.46, 0.14, 0.72, 1)

[sub_resource type="Sky" id="Sky_main"]
sky_material = SubResource("ProceduralSkyMaterial_main")

[sub_resource type="Environment" id="Environment_main"]
background_mode = 2
sky = SubResource("Sky_main")
ambient_light_source = 3
ambient_light_energy = 0.78

[node name="Main" type="Node3D"]

[node name="WorldEnvironment" type="WorldEnvironment" parent="."]
environment = SubResource("Environment_main")

[node name="DirectionalLight3D" type="DirectionalLight3D" parent="."]
transform = Transform3D(0.866025, -0.353553, 0.353553, 0, 0.707107, 0.707107, -0.5, -0.612372, 0.612372, 0, 14, 0)
light_energy = 1.2
shadow_enabled = true

[node name="AudioManager" type="Node" parent="."]
script = ExtResource("15_audio_manager")

[node name="GameManager" type="Node" parent="."]
script = ExtResource("1_game_manager")

[node name="ApiClient" type="HTTPRequest" parent="."]
script = ExtResource("2_api_client")

[node name="QuestionDataLoader" type="Node" parent="."]
script = ExtResource("4_q_loader")

[node name="DungeonGenerator" type="Node3D" parent="."]
script = ExtResource("3_dungeon_gen")
start_room_scene = ExtResource("9_start_room")
monster_arena_scene = ExtResource("10_monster_arena")
treasure_chamber_scene = ExtResource("11_treasure_chamber")
ancient_trial_scene = ExtResource("12_ancient_trial")
archers_trial_scene = ExtResource("13_archers_trial")
boss_chamber_scene = ExtResource("14_boss_chamber")

[node name="Player" parent="." instance=ExtResource("5_player_scene")]

[node name="MainHUD" parent="." instance=ExtResource("6_hud_scene")]

[node name="ChallengeModal" parent="." instance=ExtResource("7_modal_scene")]

[node name="MainMenu" parent="." instance=ExtResource("8_menu_scene")]
"""

# ------------------------------------------------------------------------------
# Pixabay Audio Guide + Godot 4.6 GDScript Files
# ------------------------------------------------------------------------------

AUDIO_PIXABAY_README = r"""
KnowBound Pixabay Audio Folder (res://assets/audio/)
====================================================

KnowBound includes built-in FNF-style synthesized music and sound effects out of
the box so audio works immediately with zero external dependencies.

To use your favorite royalty-free tracks downloaded from https://pixabay.com/music/
and https://pixabay.com/sound-effects/:

Option A (Drop-in Automatic Files):
  Place any `.mp3`, `.ogg`, or `.wav` files into this `godot_project/assets/audio/`
  folder with these names (AudioManager.gd loads them automatically on startup):
    - menu_music.mp3       (Title / Menu groove)
    - dungeon_music.mp3    (Room 1 - 4 Dungeon exploration & combat)
    - boss_music.mp3       (Room 5 Guardian Boss Battle)
    - sfx_slash.mp3        (Player Left-Click melee strike)
    - sfx_bow.mp3          (Player bow shot)
    - sfx_hit.mp3          (Enemy hit)
    - sfx_telegraph.mp3    (Monster attack telegraph warning)
    - sfx_lunge.mp3        (Monster lunge)
    - sfx_slam.mp3         (Monster shockwave slam)
    - sfx_hurt.mp3         (Player hurt)
    - sfx_dash.mp3         (Player dodge dash)
    - sfx_correct.mp3      (Correct answer / room cleared)
    - sfx_wrong.mp3        (Wrong answer / trap sprung)
    - sfx_victory.mp3      (Dungeon cleared fanfare)

Option B (In-Game File Picker):
  On the Title Screen inside Godot, click "LOAD PIXABAY MUSIC (.MP3 / .OGG / .WAV)"
  to pick any Pixabay audio file from your computer and play it live!
"""

GD_FNF_THEME = r"""
extends RefCounted
class_name FnfTheme

## Cartoonish Friday Night Funkin' inspired Theme builder.
## Purple backgrounds, vibrant yellow text, bold dark ink outlines, and comic drop shadows.

const INK := Color(0.035, 0.02, 0.08, 1.0)
const PURPLE_BG := Color(0.18, 0.04, 0.36, 0.95)
const PURPLE_PANEL := Color(0.29, 0.08, 0.54, 0.96)
const PURPLE_BTN := Color(0.42, 0.12, 0.72, 1.0)
const FNF_MAGENTA := Color(0.93, 0.28, 0.60, 1.0)
const FNF_CYAN := Color(0.13, 0.83, 0.93, 1.0)
const YELLOW_TEXT := Color(0.99, 0.88, 0.28, 1.0)
const YELLOW_BRIGHT := Color(0.98, 0.80, 0.08, 1.0)


static func make_comic_box(
	bg_color: Color,
	border_width: int = 4,
	radius: int = 14,
	shadow_px: int = 5,
	pad_x: int = 14,
	pad_y: int = 10
) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg_color
	sb.border_color = INK
	sb.set_border_width_all(border_width)
	sb.set_corner_radius_all(radius)
	sb.shadow_color = INK
	sb.shadow_size = 0
	sb.shadow_offset = Vector2(shadow_px, shadow_px)
	sb.content_margin_left = pad_x
	sb.content_margin_right = pad_x
	sb.content_margin_top = pad_y
	sb.content_margin_bottom = pad_y
	return sb


static func build_theme() -> Theme:
	var theme := Theme.new()

	var panel_sb := make_comic_box(PURPLE_PANEL, 5, 18, 6, 14, 12)
	theme.set_stylebox("panel", "PanelContainer", panel_sb)

	var btn_normal := make_comic_box(PURPLE_BTN, 4, 12, 4, 16, 10)
	var btn_hover := make_comic_box(FNF_MAGENTA, 4, 12, 4, 16, 10)
	var btn_pressed := make_comic_box(FNF_CYAN, 4, 12, 2, 16, 10)
	var btn_focus := make_comic_box(PURPLE_BTN, 4, 12, 4, 16, 10)
	btn_focus.border_color = YELLOW_TEXT

	for cls_name in ["Button", "OptionButton"]:
		theme.set_stylebox("normal", cls_name, btn_normal)
		theme.set_stylebox("hover", cls_name, btn_hover)
		theme.set_stylebox("pressed", cls_name, btn_pressed)
		theme.set_stylebox("focus", cls_name, btn_focus)
		theme.set_color("font_color", cls_name, YELLOW_TEXT)
		theme.set_color("font_hover_color", cls_name, Color(1.0, 0.98, 0.72, 1.0))
		theme.set_color("font_pressed_color", cls_name, INK)
		theme.set_color("font_focus_color", cls_name, YELLOW_TEXT)
		theme.set_color("font_outline_color", cls_name, INK)
		theme.set_constant("outline_size", cls_name, 5)
		theme.set_font_size("font_size", cls_name, 18)

	theme.set_color("font_color", "Label", YELLOW_TEXT)
	theme.set_color("font_outline_color", "Label", INK)
	theme.set_color("font_shadow_color", "Label", INK)
	theme.set_constant("outline_size", "Label", 6)
	theme.set_constant("shadow_offset_x", "Label", 2)
	theme.set_constant("shadow_offset_y", "Label", 2)
	theme.set_font_size("font_size", "Label", 17)

	theme.set_color("default_color", "RichTextLabel", YELLOW_TEXT)
	theme.set_color("font_outline_color", "RichTextLabel", INK)
	theme.set_constant("outline_size", "RichTextLabel", 5)
	theme.set_font_size("normal_font_size", "RichTextLabel", 17)

	var line_sb := make_comic_box(Color(0.14, 0.03, 0.28, 1.0), 4, 10, 3, 12, 8)
	var line_focus := make_comic_box(Color(0.20, 0.05, 0.38, 1.0), 4, 10, 3, 12, 8)
	line_focus.border_color = YELLOW_TEXT
	theme.set_stylebox("normal", "LineEdit", line_sb)
	theme.set_stylebox("focus", "LineEdit", line_focus)
	theme.set_color("font_color", "LineEdit", YELLOW_TEXT)
	theme.set_color("font_placeholder_color", "LineEdit", Color(0.95, 0.80, 0.35, 0.65))
	theme.set_color("caret_color", "LineEdit", FNF_CYAN)
	theme.set_color("font_outline_color", "LineEdit", INK)
	theme.set_constant("outline_size", "LineEdit", 4)

	var bar_bg := make_comic_box(Color(0.13, 0.03, 0.24, 1.0), 3, 10, 2, 2, 2)
	var bar_fill := make_comic_box(YELLOW_BRIGHT, 2, 8, 0, 2, 2)
	theme.set_stylebox("background", "ProgressBar", bar_bg)
	theme.set_stylebox("fill", "ProgressBar", bar_fill)
	theme.set_color("font_color", "ProgressBar", YELLOW_TEXT)
	theme.set_color("font_outline_color", "ProgressBar", INK)
	theme.set_constant("outline_size", "ProgressBar", 5)

	return theme


static func apply_to_control(root: Node) -> void:
	if root == null:
		return
	var shared_theme := build_theme()
	for child in root.get_children():
		if child is Control:
			(child as Control).theme = shared_theme


static func style_primary_button(btn: Button, bg: Color = YELLOW_BRIGHT, text_col: Color = INK) -> void:
	if btn == null:
		return
	btn.add_theme_stylebox_override("normal", make_comic_box(bg, 4, 14, 5, 18, 12))
	btn.add_theme_stylebox_override("hover", make_comic_box(Color(1.0, 0.90, 0.25, 1.0), 4, 14, 5, 18, 12))
	btn.add_theme_stylebox_override("pressed", make_comic_box(FNF_CYAN, 4, 14, 2, 18, 12))
	btn.add_theme_color_override("font_color", text_col)
	btn.add_theme_color_override("font_hover_color", text_col)
	btn.add_theme_color_override("font_pressed_color", INK)
	btn.add_theme_constant_override("outline_size", 0)
	btn.add_theme_font_size_override("font_size", 21)
"""

GD_ANIMATED_SPRITE_FACTORY = r"""
extends RefCounted
class_name AnimatedSpriteFactory

## Procedurally generates crisp cartoonish FNF-styled animated character sprites
## (bold black outlines, vibrant palette, idle/walk/attack/telegraph/hurt frames)
## and attaches an AnimatedSprite3D to 3D characters while preserving custom model hooks.

const TEX_SIZE := 96
const INK := Color(0.035, 0.02, 0.08, 1.0)


static func attach_sprite_to(
	visual_root: Node3D,
	archetype: String,
	pixel_size: float = 0.024,
	y_offset: float = 1.08
) -> AnimatedSprite3D:
	if visual_root == null:
		return null

	for child in visual_root.get_children():
		if child is MeshInstance3D:
			child.visible = false
		elif child is AnimatedSprite3D:
			child.queue_free()

	var sprite := AnimatedSprite3D.new()
	sprite.name = "AnimatedCharacterSprite"
	sprite.sprite_frames = build_sprite_frames(archetype)
	sprite.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	sprite.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	sprite.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
	sprite.pixel_size = pixel_size
	sprite.position = Vector3(0.0, y_offset, 0.0)
	sprite.play("idle")
	visual_root.add_child(sprite)
	return sprite


static func build_sprite_frames(archetype: String) -> SpriteFrames:
	var frames := SpriteFrames.new()
	if frames.has_animation("default"):
		frames.remove_animation("default")

	_add_anim(frames, archetype, "idle", 4, 7.0, true)
	_add_anim(frames, archetype, "walk", 4, 11.0, true)
	_add_anim(frames, archetype, "attack", 3, 14.0, false)
	_add_anim(frames, archetype, "telegraph", 2, 10.0, true)
	_add_anim(frames, archetype, "hurt", 2, 12.0, false)
	return frames


static func _add_anim(
	frames: SpriteFrames,
	archetype: String,
	anim_name: String,
	count: int,
	fps: float,
	loop: bool
) -> void:
	frames.add_animation(anim_name)
	frames.set_animation_speed(anim_name, fps)
	frames.set_animation_loop(anim_name, loop)
	for i in range(count):
		var img := _draw_character_frame(archetype, anim_name, i)
		var tex := ImageTexture.create_from_image(img)
		frames.add_frame(anim_name, tex)


static func _draw_character_frame(archetype: String, anim: String, frame_idx: int) -> Image:
	var img := Image.create_empty(TEX_SIZE, TEX_SIZE, false, Image.FORMAT_RGBA8)
	img.fill(Color(0, 0, 0, 0))

	var body_col := Color(0.14, 0.75, 0.92, 1.0)
	var accent_col := Color(0.98, 0.82, 0.14, 1.0)
	var trim_col := Color(0.45, 0.16, 0.78, 1.0)
	var eye_col := Color(1.0, 0.98, 0.85, 1.0)

	if archetype == "arena_monster":
		body_col = Color(0.78, 0.14, 0.44, 1.0)
		accent_col = Color(0.99, 0.86, 0.18, 1.0)
		trim_col = Color(0.38, 0.08, 0.56, 1.0)
		eye_col = Color(0.99, 0.90, 0.20, 1.0)
	elif archetype == "boss_guardian":
		body_col = Color(0.48, 0.10, 0.74, 1.0)
		accent_col = Color(0.99, 0.82, 0.15, 1.0)
		trim_col = Color(0.94, 0.22, 0.56, 1.0)
		eye_col = Color(0.18, 0.95, 0.96, 1.0)

	if anim == "hurt" and frame_idx % 2 == 0:
		body_col = Color(1.0, 0.95, 0.85, 1.0)
		accent_col = Color(0.98, 0.26, 0.32, 1.0)
	elif anim == "telegraph":
		body_col = Color(0.98, 0.25, 0.38, 1.0) if frame_idx % 2 == 0 else Color(0.99, 0.78, 0.14, 1.0)
		eye_col = Color(1.0, 1.0, 1.0, 1.0)

	var bob_y := 0
	var tilt_x := 0
	var leg_offset := 0
	var weapon_swing := 0
	if anim == "idle":
		bob_y = [0, 2, 3, 1][frame_idx % 4]
	elif anim == "walk":
		bob_y = [0, -3, 0, -3][frame_idx % 4]
		leg_offset = [-5, 0, 5, 0][frame_idx % 4]
		tilt_x = [-1, 0, 1, 0][frame_idx % 4]
	elif anim == "attack":
		bob_y = -2
		tilt_x = 4
		weapon_swing = [0, 1, 2][frame_idx % 3]
	elif anim == "telegraph":
		bob_y = 4
		tilt_x = -2 if frame_idx == 0 else 2
	elif anim == "hurt":
		bob_y = -2
		tilt_x = -4

	var cx := 48 + tilt_x
	var base_y := 86

	# Shadow
	_fill_ellipse(img, 48, 88, 22, 5, Color(0.05, 0.02, 0.12, 0.45))

	# Legs / Feet with thick outline
	_fill_outlined_circle(img, cx - 10 + leg_offset, base_y - 8, 8, trim_col, 3)
	_fill_outlined_circle(img, cx + 10 - leg_offset, base_y - 8, 8, trim_col, 3)

	# Torso
	var torso_w := 20 if archetype == "player" else 25
	var torso_h := 22 if archetype == "player" else 25
	_fill_outlined_ellipse(img, cx, 60 + bob_y, torso_w, torso_h, body_col, 4)
	_fill_ellipse(img, cx, 62 + bob_y, torso_w - 8, torso_h - 9, trim_col)

	# Head
	var head_r := 18 if archetype == "player" else 21
	var head_y := 34 + bob_y
	if archetype == "arena_monster" or archetype == "boss_guardian":
		# Cartoon Horns / Crown spikes
		_fill_outlined_triangle(img, Vector2(cx - 18, head_y - 8), Vector2(cx - 28, head_y - 30), Vector2(cx - 6, head_y - 16), accent_col, 3)
		_fill_outlined_triangle(img, Vector2(cx + 18, head_y - 8), Vector2(cx + 28, head_y - 30), Vector2(cx + 6, head_y - 16), accent_col, 3)
		if archetype == "boss_guardian":
			_fill_outlined_triangle(img, Vector2(cx - 7, head_y - 14), Vector2(cx, head_y - 33), Vector2(cx + 7, head_y - 14), accent_col, 3)

	_fill_outlined_circle(img, cx, head_y, head_r, body_col, 4)

	if archetype == "player":
		# FNF-style backward cap / visor brim
		_fill_outlined_ellipse(img, cx - 2, head_y - 12, 19, 8, accent_col, 3)
		_fill_outlined_ellipse(img, cx + 14, head_y - 10, 10, 4, accent_col, 3)

	# Expressive cartoon eyes
	_fill_outlined_circle(img, cx - 6, head_y - 1, 5, eye_col, 2)
	_fill_outlined_circle(img, cx + 7, head_y - 1, 5, eye_col, 2)
	_fill_ellipse(img, cx - 5, head_y - 1, 2, 3, INK)
	_fill_ellipse(img, cx + 8, head_y - 1, 2, 3, INK)

	# Mouth / Fangs
	if archetype == "player":
		_fill_ellipse(img, cx + 1, head_y + 9, 6, 3, INK)
		_fill_ellipse(img, cx + 1, head_y + 10, 4, 2, Color(0.95, 0.35, 0.55, 1.0))
	else:
		_fill_outlined_ellipse(img, cx, head_y + 9, 10, 5, INK, 2)
		_fill_ellipse(img, cx - 5, head_y + 7, 2, 3, accent_col)
		_fill_ellipse(img, cx + 5, head_y + 7, 2, 3, accent_col)

	# Hands & Cartoon Slash / Weapon Arc
	_fill_outlined_circle(img, cx - 21, 58 + bob_y, 7, accent_col, 3)
	var hand_rx := cx + 21 + weapon_swing * 6
	var hand_ry := 56 + bob_y - weapon_swing * 8
	_fill_outlined_circle(img, hand_rx, hand_ry, 7, accent_col, 3)

	if anim == "attack":
		# Bold comic slash arc
		var arc_col := accent_col if archetype == "player" else Color(0.98, 0.22, 0.45, 1.0)
		_fill_outlined_triangle(
			img,
			Vector2(hand_rx, hand_ry - 4),
			Vector2(mini(TEX_SIZE - 4, hand_rx + 20), maxi(6, hand_ry - 24)),
			Vector2(mini(TEX_SIZE - 4, hand_rx + 18), mini(TEX_SIZE - 6, hand_ry + 12)),
			arc_col,
			3
		)

	return img


static func _fill_outlined_circle(img: Image, cx: int, cy: int, r: int, col: Color, outline: int) -> void:
	_fill_ellipse(img, cx, cy, r + outline, r + outline, INK)
	_fill_ellipse(img, cx, cy, r, r, col)


static func _fill_outlined_ellipse(img: Image, cx: int, cy: int, rx: int, ry: int, col: Color, outline: int) -> void:
	_fill_ellipse(img, cx, cy, rx + outline, ry + outline, INK)
	_fill_ellipse(img, cx, cy, rx, ry, col)


static func _fill_ellipse(img: Image, cx: int, cy: int, rx: int, ry: int, col: Color) -> void:
	if rx <= 0 or ry <= 0:
		return
	var min_x := maxi(0, cx - rx)
	var max_x := mini(TEX_SIZE - 1, cx + rx)
	var min_y := maxi(0, cy - ry)
	var max_y := mini(TEX_SIZE - 1, cy + ry)
	var rx2 := float(rx * rx)
	var ry2 := float(ry * ry)
	for y in range(min_y, max_y + 1):
		var dy := float(y - cy)
		for x in range(min_x, max_x + 1):
			var dx := float(x - cx)
			if (dx * dx) / rx2 + (dy * dy) / ry2 <= 1.0:
				img.set_pixel(x, y, col)


static func _fill_outlined_triangle(
	img: Image,
	a: Vector2,
	b: Vector2,
	c: Vector2,
	col: Color,
	outline: int
) -> void:
	var center := (a + b + c) / 3.0
	var oa := center + (a - center).normalized() * ((a - center).length() + float(outline))
	var ob := center + (b - center).normalized() * ((b - center).length() + float(outline))
	var oc := center + (c - center).normalized() * ((c - center).length() + float(outline))
	_fill_triangle(img, oa, ob, oc, INK)
	_fill_triangle(img, a, b, c, col)


static func _fill_triangle(img: Image, a: Vector2, b: Vector2, c: Vector2, col: Color) -> void:
	var min_x := maxi(0, int(floor(minf(a.x, minf(b.x, c.x)))))
	var max_x := mini(TEX_SIZE - 1, int(ceil(maxf(a.x, maxf(b.x, c.x)))))
	var min_y := maxi(0, int(floor(minf(a.y, minf(b.y, c.y)))))
	var max_y := mini(TEX_SIZE - 1, int(ceil(maxf(a.y, maxf(b.y, c.y)))))
	for y in range(min_y, max_y + 1):
		for x in range(min_x, max_x + 1):
			var p := Vector2(float(x) + 0.5, float(y) + 0.5)
			if _point_in_triangle(p, a, b, c):
				img.set_pixel(x, y, col)


static func _point_in_triangle(p: Vector2, a: Vector2, b: Vector2, c: Vector2) -> bool:
	var d1 := (p.x - b.x) * (a.y - b.y) - (a.x - b.x) * (p.y - b.y)
	var d2 := (p.x - c.x) * (b.y - c.y) - (b.x - c.x) * (p.y - c.y)
	var d3 := (p.x - a.x) * (c.y - a.y) - (c.x - a.x) * (p.y - a.y)
	var has_neg := (d1 < 0.0) or (d2 < 0.0) or (d3 < 0.0)
	var has_pos := (d1 > 0.0) or (d2 > 0.0) or (d3 > 0.0)
	return not (has_neg and has_pos)
"""

GD_AUDIO_MANAGER = r"""
extends Node
class_name AudioManager

## Unified Music & SFX manager supporting drop-in Pixabay MP3/OGG/WAV files in
## `res://assets/audio/`, live FileDialog Pixabay loading, and automatic built-in
## FNF-style synthesized AudioStreamWAV music + SFX fallback so sound works out of the box.

const SAMPLE_RATE := 22050
const AUDIO_DIR := "res://assets/audio/"

var music_player: AudioStreamPlayer
var sfx_players: Array[AudioStreamPlayer] = []
var _sfx_cursor: int = 0
var _sfx_cache: Dictionary = {}
var _music_cache: Dictionary = {}
var _current_music_state: String = ""
var _custom_music_stream: AudioStream = null
var muted: bool = false


func _ready() -> void:
	add_to_group("audio_manager")
	music_player = AudioStreamPlayer.new()
	music_player.name = "MusicPlayer"
	music_player.volume_db = -7.0
	add_child(music_player)

	for i in range(8):
		var sp := AudioStreamPlayer.new()
		sp.name = "SfxPlayer_%d" % i
		sp.volume_db = -3.0
		add_child(sp)
		sfx_players.append(sp)

	_preload_music_and_sfx()


static func play_sfx_global(tree: SceneTree, sfx_name: String) -> void:
	if tree == null:
		return
	var mgr := tree.get_first_node_in_group("audio_manager") as AudioManager
	if mgr != null:
		mgr.play_sfx(sfx_name)


static func set_music_global(tree: SceneTree, state: String) -> void:
	if tree == null:
		return
	var mgr := tree.get_first_node_in_group("audio_manager") as AudioManager
	if mgr != null:
		mgr.play_music_state(state)


func toggle_mute() -> bool:
	muted = not muted
	music_player.stream_paused = muted
	for sp in sfx_players:
		if muted:
			sp.stop()
	return muted


func load_external_audio(file_path: String) -> String:
	var stream := _load_audio_file(file_path)
	if stream == null:
		return ""
	_custom_music_stream = stream
	_set_looping(stream, true)
	music_player.stream = stream
	if not muted:
		music_player.play()
	return file_path.get_file()


func play_music_state(state: String) -> void:
	if _custom_music_stream != null:
		if not music_player.playing and not muted:
			music_player.stream = _custom_music_stream
			music_player.play()
		return
	if _current_music_state == state and music_player.playing:
		return
	_current_music_state = state
	var stream: AudioStream = _music_cache.get(state, null) as AudioStream
	if stream == null:
		return
	music_player.stream = stream
	if not muted:
		music_player.play()


func play_sfx(sfx_name: String) -> void:
	if muted:
		return
	var stream: AudioStream = _sfx_cache.get(sfx_name, null) as AudioStream
	if stream == null:
		return
	var player := sfx_players[_sfx_cursor % sfx_players.size()]
	_sfx_cursor += 1
	player.stream = stream
	player.play()


func _preload_music_and_sfx() -> void:
	_music_cache["menu"] = _load_pixabay_or_synth("menu_music", func(): return _build_fnf_music(112.0, [261.63, 311.13, 349.23, 392.00], 8))
	_music_cache["dungeon"] = _load_pixabay_or_synth("dungeon_music", func(): return _build_fnf_music(124.0, [196.00, 233.08, 261.63, 293.66], 8))
	_music_cache["boss"] = _load_pixabay_or_synth("boss_music", func(): return _build_fnf_music(138.0, [174.61, 207.65, 233.08, 261.63], 8))

	_sfx_cache["ui_click"] = _load_pixabay_or_synth("sfx_ui_click", func(): return _synth_sweep(580.0, 880.0, 0.08, "square", 0.35))
	_sfx_cache["slash"] = _load_pixabay_or_synth("sfx_slash", func(): return _synth_sweep(680.0, 180.0, 0.14, "saw", 0.45))
	_sfx_cache["bow"] = _load_pixabay_or_synth("sfx_bow", func(): return _synth_sweep(880.0, 320.0, 0.16, "triangle", 0.4))
	_sfx_cache["hit"] = _load_pixabay_or_synth("sfx_hit", func(): return _synth_sweep(260.0, 75.0, 0.16, "square", 0.55))
	_sfx_cache["telegraph"] = _load_pixabay_or_synth("sfx_telegraph", func(): return _synth_sweep(340.0, 720.0, 0.28, "saw", 0.38))
	_sfx_cache["lunge"] = _load_pixabay_or_synth("sfx_lunge", func(): return _synth_sweep(420.0, 140.0, 0.22, "saw", 0.48))
	_sfx_cache["slam"] = _load_pixabay_or_synth("sfx_slam", func(): return _synth_sweep(170.0, 42.0, 0.34, "square", 0.6))
	_sfx_cache["hurt"] = _load_pixabay_or_synth("sfx_hurt", func(): return _synth_sweep(220.0, 90.0, 0.24, "saw", 0.52))
	_sfx_cache["dash"] = _load_pixabay_or_synth("sfx_dash", func(): return _synth_sweep(320.0, 760.0, 0.12, "triangle", 0.38))
	_sfx_cache["pickup"] = _load_pixabay_or_synth("sfx_pickup", func(): return _synth_arpeggio([523.25, 659.25, 783.99], 0.07))
	_sfx_cache["chest_open"] = _load_pixabay_or_synth("sfx_chest", func(): return _synth_arpeggio([392.0, 493.88, 587.33], 0.08))
	_sfx_cache["rune_step"] = _load_pixabay_or_synth("sfx_rune", func(): return _synth_sweep(440.0, 660.0, 0.14, "sine", 0.45))
	_sfx_cache["correct"] = _load_pixabay_or_synth("sfx_correct", func(): return _synth_arpeggio([523.25, 659.25, 783.99, 1046.5], 0.09))
	_sfx_cache["wrong"] = _load_pixabay_or_synth("sfx_wrong", func(): return _synth_arpeggio([246.94, 220.0, 174.61], 0.11))
	_sfx_cache["victory"] = _load_pixabay_or_synth("sfx_victory", func(): return _synth_arpeggio([523.25, 659.25, 783.99, 1046.5, 1318.5], 0.12))


func _load_pixabay_or_synth(base_name: String, synth_fn: Callable) -> AudioStream:
	for ext in [".mp3", ".ogg", ".wav"]:
		var candidate := AUDIO_DIR + base_name + ext
		if FileAccess.file_exists(candidate):
			var stream := _load_audio_file(candidate)
			if stream != null:
				_set_looping(stream, base_name.ends_with("music"))
				return stream
	var built: AudioStream = synth_fn.call() as AudioStream
	_set_looping(built, base_name.ends_with("music"))
	return built


func _load_audio_file(path: String) -> AudioStream:
	var lower := path.to_lower()
	if lower.ends_with(".mp3"):
		var bytes := FileAccess.get_file_as_bytes(path)
		if bytes.is_empty():
			return null
		var mp3 := AudioStreamMP3.new()
		mp3.data = bytes
		return mp3
	elif lower.ends_with(".ogg"):
		return AudioStreamOggVorbis.load_from_file(path)
	elif lower.ends_with(".wav"):
		if path.begins_with("res://"):
			return ResourceLoader.load(path) as AudioStream
	return null


func _set_looping(stream: AudioStream, should_loop: bool) -> void:
	if stream is AudioStreamWAV:
		(stream as AudioStreamWAV).loop_mode = AudioStreamWAV.LOOP_FORWARD if should_loop else AudioStreamWAV.LOOP_DISABLED
	elif stream is AudioStreamMP3:
		(stream as AudioStreamMP3).loop = should_loop
	elif stream is AudioStreamOggVorbis:
		(stream as AudioStreamOggVorbis).loop = should_loop


func _synth_sweep(f0: float, f1: float, duration: float, wave: String, gain: float) -> AudioStreamWAV:
	var n := maxi(1, int(duration * SAMPLE_RATE))
	var pcm := PackedByteArray()
	pcm.resize(n * 2)
	var phase := 0.0
	for i in range(n):
		var t := float(i) / float(n)
		var freq := lerpf(f0, f1, t)
		phase += TAU * freq / float(SAMPLE_RATE)
		var env := (1.0 - t) * minf(1.0, t * 24.0)
		var sample_val := _wave_sample(phase, wave) * env * gain
		var s16 := clampi(int(sample_val * 32767.0), -32767, 32767)
		pcm.encode_s16(i * 2, s16)
	return _make_wav(pcm)


func _synth_arpeggio(freqs: Array, step_sec: float) -> AudioStreamWAV:
	var step_n := maxi(1, int(step_sec * SAMPLE_RATE))
	var total_n := step_n * freqs.size()
	var pcm := PackedByteArray()
	pcm.resize(total_n * 2)
	for idx in range(freqs.size()):
		var freq := float(freqs[idx])
		var phase := 0.0
		for j in range(step_n):
			var local_t := float(j) / float(step_n)
			phase += TAU * freq / float(SAMPLE_RATE)
			var env := (1.0 - local_t * 0.75) * minf(1.0, local_t * 20.0)
			var val := (_wave_sample(phase, "square") * 0.55 + _wave_sample(phase * 2.0, "sine") * 0.45) * env * 0.42
			var s16 := clampi(int(val * 32767.0), -32767, 32767)
			pcm.encode_s16((idx * step_n + j) * 2, s16)
	return _make_wav(pcm)


func _build_fnf_music(bpm: float, notes: Array, bars: int) -> AudioStreamWAV:
	var step_sec := (60.0 / bpm) * 0.5
	var step_n := maxi(1, int(step_sec * SAMPLE_RATE))
	var total_steps := bars * 4
	var total_n := step_n * total_steps
	var pcm := PackedByteArray()
	pcm.resize(total_n * 2)
	var bass_phase := 0.0
	var lead_phase := 0.0
	var pattern := [0, 2, 1, 3, 0, 2, 3, 1]

	for s in range(total_steps):
		var root := float(notes[pattern[s % pattern.size()]])
		var bass_freq := root * 0.5
		var lead_freq := root * (2.0 if s % 4 == 2 else 1.0)
		var is_kick := (s % 2 == 0)
		for j in range(step_n):
			var lt := float(j) / float(step_n)
			bass_phase += TAU * bass_freq / float(SAMPLE_RATE)
			lead_phase += TAU * lead_freq / float(SAMPLE_RATE)
			var env := (1.0 - lt * 0.65)
			var bass_v := _wave_sample(bass_phase, "saw") * 0.24 * env
			var lead_v := _wave_sample(lead_phase, "square") * 0.16 * env if (s % 2 == 1 or s % 4 == 0) else 0.0
			var kick_v := 0.0
			if is_kick and lt < 0.35:
				var kt := lt / 0.35
				kick_v = sin(TAU * lerpf(130.0, 45.0, kt) * (float(j) / float(SAMPLE_RATE))) * (1.0 - kt) * 0.38
			var mix := (bass_v + lead_v + kick_v) * 0.72
			var s16 := clampi(int(mix * 32767.0), -32767, 32767)
			pcm.encode_s16((s * step_n + j) * 2, s16)

	var wav := _make_wav(pcm)
	wav.loop_mode = AudioStreamWAV.LOOP_FORWARD
	wav.loop_begin = 0
	wav.loop_end = total_n
	return wav


func _wave_sample(phase: float, wave: String) -> float:
	var s := sin(phase)
	match wave:
		"square":
			return 1.0 if s >= 0.0 else -1.0
		"saw":
			return 2.0 * (fposmod(phase / TAU, 1.0)) - 1.0
		"triangle":
			return 2.0 * absf(2.0 * fposmod(phase / TAU, 1.0) - 1.0) - 1.0
		_:
			return s


func _make_wav(pcm: PackedByteArray) -> AudioStreamWAV:
	var wav := AudioStreamWAV.new()
	wav.format = AudioStreamWAV.FORMAT_16_BITS
	wav.mix_rate = SAMPLE_RATE
	wav.stereo = false
	wav.data = pcm
	return wav
"""

GD_QUESTION_DATA_LOADER = r"""
extends Node
class_name QuestionDataLoader

## Reusable JSON question loader that keeps educational content separate from
## room gameplay mechanics. Reads KnowBound JSON payloads from `res://` or user files.

@export var default_json_path: String = "res://data/questions.json"


func load_json_file(file_path: String = default_json_path) -> Dictionary:
	if not FileAccess.file_exists(file_path):
		push_warning("QuestionDataLoader: JSON file not found at %s" % file_path)
		return {}
	var raw_text := FileAccess.get_file_as_string(file_path)
	return load_from_json_string(raw_text)


func load_from_json_string(raw_text: String) -> Dictionary:
	var parsed = JSON.parse_string(raw_text)
	if not (parsed is Dictionary):
		push_warning("QuestionDataLoader: Invalid JSON root object.")
		return {}
	return parsed


func extract_questions(payload: Dictionary) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	var raw_list = payload.get("questions", [])
	if raw_list is Array:
		for item in raw_list:
			if item is Dictionary:
				out.append(normalize_question(item))
	return out


func get_first_question_for_room_type(
	room_type: String,
	file_path: String = default_json_path
) -> Dictionary:
	var payload := load_json_file(file_path)
	var questions := extract_questions(payload)
	for q in questions:
		if str(q.get("room_type", "")) == room_type:
			return q
	if questions.size() > 0:
		return questions[0]
	return {}


func normalize_question(q: Dictionary) -> Dictionary:
	var normalized := q.duplicate(true)
	if not normalized.has("choices"):
		normalized["choices"] = []
	if not normalized.has("match_pairs"):
		normalized["match_pairs"] = []
	if not normalized.has("sequence_steps"):
		normalized["sequence_steps"] = []
	if not normalized.has("boss_rounds"):
		normalized["boss_rounds"] = []
	return normalized
"""

GD_ARROW_PROJECTILE = r"""
extends Area3D
class_name ArrowProjectile

## Projectile fired by PlayerController in Archer's Trial (and free exploration).

@export var speed: float = 28.0
@export var lifetime: float = 3.0

var shooter: Node = null
var _age: float = 0.0
var _consumed: bool = false


func _ready() -> void:
	area_entered.connect(_on_area_entered)
	body_entered.connect(_on_body_entered)


func _physics_process(delta: float) -> void:
	if _consumed:
		return
	global_position += -global_transform.basis.z * speed * delta
	_age += delta
	if _age >= lifetime:
		queue_free()


func _on_area_entered(area: Area3D) -> void:
	if _consumed:
		return
	if area.is_in_group("archery_target"):
		_consumed = true
		var target_room: ArchersTrialRoom = area.get_meta("room_ref", null) as ArchersTrialRoom
		if target_room != null:
			target_room.on_target_hit_by_arrow(area)
		queue_free()
	elif area.is_in_group("arena_monster_hitbox"):
		_consumed = true
		var monster_room: MonsterArenaRoom = area.get_meta("room_ref", null) as MonsterArenaRoom
		if monster_room != null:
			monster_room.damage_monster(25)
		queue_free()


func _on_body_entered(body: Node3D) -> void:
	if _consumed or body == shooter:
		return
	if body.is_in_group("arena_monster"):
		_consumed = true
		var monster_room: MonsterArenaRoom = body.get_meta("room_ref", null) as MonsterArenaRoom
		if monster_room != null:
			monster_room.damage_monster(25)
		queue_free()
	elif not (body is PlayerController):
		_consumed = true
		queue_free()
"""

GD_PLAYER_CONTROLLER = r"""
extends CharacterBody3D
class_name PlayerController

## 3rd-person character controller using SpringArm3D + Camera3D.
## Supports WASD camera-relative movement, dodge-dash ([Shift] / Right Click),
## carrying collectible orbs, interacting ([E]), and attacking / firing arrows (Left Click / [F]).
##
## ASSET SWAP HOOK:
## Assign a custom PackedScene in the Godot Inspector (`custom_character_model`)
## or replace children under `VisualPlaceholder` in `Player.tscn`.

@export var move_speed: float = 7.2
@export var jump_velocity: float = 5.0
@export var mouse_sensitivity: float = 0.0025
@export var turn_speed: float = 10.0
@export var max_hp: int = 100
@export var custom_character_model: PackedScene
@export var arrow_scene: PackedScene

@onready var visual_placeholder: Node3D = $VisualPlaceholder
@onready var carry_socket: Marker3D = $VisualPlaceholder/CarrySocket
@onready var bow_muzzle: Marker3D = $BowMuzzle
@onready var camera_pivot: Node3D = $CameraPivot
@onready var spring_arm: SpringArm3D = $CameraPivot/SpringArm3D
@onready var camera: Camera3D = $CameraPivot/SpringArm3D/Camera3D
@onready var interaction_area: Area3D = $InteractionArea

var gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")
var input_locked: bool = true
var hp: int = 100
var score: int = 0
var carried_orb_payload: Dictionary = {}
var _carried_orb_visual: MeshInstance3D = null
var _pitch: float = -0.25
var _yaw: float = 0.0
var _nearby_areas: Array[Area3D] = []
var _attack_cooldown: float = 0.0
var _invuln_timer: float = 0.0
var _dash_timer: float = 0.0
var _dash_cooldown: float = 0.0
var _dash_dir: Vector3 = Vector3.ZERO
var _anim_lock_timer: float = 0.0
var _sprite: AnimatedSprite3D = null

signal interact_requested(target_node: Node)
signal hp_changed(current_hp: int, max_hp_val: int)
signal score_changed(new_score: int)
signal player_defeated


func _ready() -> void:
	_apply_custom_character_model()
	camera_pivot.rotation.x = _pitch
	interaction_area.area_entered.connect(_on_area_entered)
	interaction_area.area_exited.connect(_on_area_exited)


func _apply_custom_character_model() -> void:
	if custom_character_model != null:
		for child in visual_placeholder.get_children():
			if child.name != "CarrySocket":
				child.queue_free()
		var custom_instance := custom_character_model.instantiate()
		visual_placeholder.add_child(custom_instance)
		return
	_sprite = AnimatedSpriteFactory.attach_sprite_to(visual_placeholder, "player", 0.023, 1.05)


func set_input_locked(locked: bool) -> void:
	input_locked = locked
	if locked:
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


func reset_stats() -> void:
	hp = max_hp
	score = 0
	_invuln_timer = 0.0
	_dash_timer = 0.0
	_dash_cooldown = 0.0
	clear_carried_orb()
	hp_changed.emit(hp, max_hp)
	score_changed.emit(score)


func try_combat_damage(amount: int, knockback_dir: Vector3 = Vector3.ZERO) -> bool:
	if _invuln_timer > 0.0 or _dash_timer > 0.0:
		return false
	_invuln_timer = 0.85
	if knockback_dir.length() > 0.01:
		var flat := Vector3(knockback_dir.x, 0.0, knockback_dir.z).normalized()
		velocity.x = flat.x * 11.5
		velocity.z = flat.z * 11.5
		velocity.y = 3.2
	take_damage(amount)
	return true


func take_damage(amount: int) -> void:
	hp = maxi(0, hp - amount)
	_play_sprite_anim("hurt", 0.25)
	AudioManager.play_sfx_global(get_tree(), "hurt")
	hp_changed.emit(hp, max_hp)
	if hp <= 0:
		player_defeated.emit()


func heal(amount: int) -> void:
	hp = mini(max_hp, hp + amount)
	hp_changed.emit(hp, max_hp)


func add_score(points: int) -> void:
	score += points
	score_changed.emit(score)


func has_carried_orb() -> bool:
	return not carried_orb_payload.is_empty()


func pick_up_orb(payload: Dictionary) -> void:
	clear_carried_orb()
	carried_orb_payload = payload.duplicate(true)
	var orb_mesh := MeshInstance3D.new()
	var sphere := SphereMesh.new()
	sphere.radius = 0.28
	sphere.height = 0.56
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.98, 0.8, 0.2, 1)
	mat.emission_enabled = true
	mat.emission = Color(0.92, 0.65, 0.12, 1)
	sphere.material = mat
	orb_mesh.mesh = sphere
	carry_socket.add_child(orb_mesh)
	_carried_orb_visual = orb_mesh


func clear_carried_orb() -> void:
	carried_orb_payload.clear()
	if _carried_orb_visual != null and is_instance_valid(_carried_orb_visual):
		_carried_orb_visual.queue_free()
	_carried_orb_visual = null


func _unhandled_input(event: InputEvent) -> void:
	if input_locked:
		return

	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		if Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
		_trigger_attack_or_shoot()

	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_RIGHT:
		_try_dash()

	if event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_SHIFT:
		_try_dash()

	if event.is_action_pressed("ui_cancel"):
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE

	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		_yaw -= event.relative.x * mouse_sensitivity
		_pitch = clamp(_pitch - event.relative.y * mouse_sensitivity, -1.1, 0.4)
		camera_pivot.rotation = Vector3(_pitch, _yaw, 0.0)

	if event.is_action_pressed("interact"):
		var target := _find_closest_interactable()
		if target != null:
			interact_requested.emit(target)

	if event.is_action_pressed("attack_or_shoot"):
		_trigger_attack_or_shoot()


func _try_dash() -> void:
	if _dash_cooldown > 0.0 or _dash_timer > 0.0:
		return
	var input_vec := Input.get_vector("move_left", "move_right", "move_forward", "move_backward")
	var cam_basis := camera.global_transform.basis
	var forward := -cam_basis.z
	forward.y = 0.0
	forward = forward.normalized()
	var right := cam_basis.x
	right.y = 0.0
	right = right.normalized()
	var dir := (right * input_vec.x - forward * input_vec.y)
	if dir.length() < 0.05:
		dir = forward
	_dash_dir = dir.normalized()
	_dash_timer = 0.22
	_dash_cooldown = 0.85
	_invuln_timer = maxf(_invuln_timer, 0.28)
	AudioManager.play_sfx_global(get_tree(), "dash")


func _physics_process(delta: float) -> void:
	if _attack_cooldown > 0.0:
		_attack_cooldown -= delta
	if _invuln_timer > 0.0:
		_invuln_timer -= delta
	if _dash_cooldown > 0.0:
		_dash_cooldown -= delta
	if _anim_lock_timer > 0.0:
		_anim_lock_timer -= delta

	if not is_on_floor():
		velocity.y -= gravity * delta

	if input_locked:
		velocity.x = move_toward(velocity.x, 0.0, move_speed)
		velocity.z = move_toward(velocity.z, 0.0, move_speed)
		move_and_slide()
		_update_sprite_visual(Vector3.ZERO)
		return

	if Input.is_action_just_pressed("jump") and is_on_floor():
		velocity.y = jump_velocity
		_invuln_timer = maxf(_invuln_timer, 0.20)

	var input_vec := Input.get_vector("move_left", "move_right", "move_forward", "move_backward")
	var cam_basis := camera.global_transform.basis
	var forward := -cam_basis.z
	forward.y = 0.0
	forward = forward.normalized()
	var right := cam_basis.x
	right.y = 0.0
	right = right.normalized()

	var move_dir := (right * input_vec.x - forward * input_vec.y)
	if _dash_timer > 0.0:
		_dash_timer -= delta
		velocity.x = _dash_dir.x * 16.5
		velocity.z = _dash_dir.z * 16.5
	elif move_dir.length() > 0.01:
		move_dir = move_dir.normalized()
		velocity.x = move_dir.x * move_speed
		velocity.z = move_dir.z * move_speed
		var target_yaw := atan2(-move_dir.x, -move_dir.z)
		visual_placeholder.rotation.y = lerp_angle(
			visual_placeholder.rotation.y, target_yaw, turn_speed * delta
		)
	else:
		velocity.x = move_toward(velocity.x, 0.0, move_speed * 8.0 * delta)
		velocity.z = move_toward(velocity.z, 0.0, move_speed * 8.0 * delta)

	move_and_slide()
	_update_sprite_visual(move_dir)


func _update_sprite_visual(move_dir: Vector3) -> void:
	if _sprite == null or not is_instance_valid(_sprite):
		return
	if _invuln_timer > 0.0:
		_sprite.modulate = Color(1.0, 0.92, 0.35, 0.65 if int(_invuln_timer * 20.0) % 2 == 0 else 1.0)
	else:
		_sprite.modulate = Color(1, 1, 1, 1)

	if move_dir.length() > 0.05 and camera != null:
		var cam_right := camera.global_transform.basis.x
		cam_right.y = 0.0
		cam_right = cam_right.normalized()
		var side := move_dir.dot(cam_right)
		if absf(side) > 0.12:
			_sprite.flip_h = side < 0.0

	if _anim_lock_timer <= 0.0:
		var target_anim := "walk" if Vector2(velocity.x, velocity.z).length() > 0.4 else "idle"
		if _sprite.animation != target_anim:
			_sprite.play(target_anim)


func _play_sprite_anim(anim_name: String, lock_time: float) -> void:
	if _sprite == null or not is_instance_valid(_sprite):
		return
	_anim_lock_timer = lock_time
	_sprite.play(anim_name)


func _trigger_attack_or_shoot() -> void:
	if _attack_cooldown > 0.0:
		return
	_attack_cooldown = 0.28
	_play_sprite_anim("attack", 0.24)

	# Melee strike check against nearby Arena Monster (supports Left Click up to 3.8m)
	for area in _nearby_areas:
		if not is_instance_valid(area):
			continue
		if area.is_in_group("arena_monster_hitbox"):
			var room_ref: MonsterArenaRoom = area.get_meta("room_ref", null) as MonsterArenaRoom
			if room_ref != null and not room_ref.monster_defeated:
				AudioManager.play_sfx_global(get_tree(), "slash")
				room_ref.damage_monster(25, global_position)
				return

	for m_node in get_tree().get_nodes_in_group("arena_monster"):
		if m_node is Node3D and is_instance_valid(m_node) and (m_node as Node3D).visible:
			var d := global_position.distance_to((m_node as Node3D).global_position)
			if d <= 3.85:
				var m_room: MonsterArenaRoom = m_node.get_meta("room_ref", null) as MonsterArenaRoom
				if m_room != null and not m_room.monster_defeated:
					AudioManager.play_sfx_global(get_tree(), "slash")
					m_room.damage_monster(25, global_position)
					return

	# Otherwise fire an arrow aimed along camera center crosshair
	if arrow_scene == null:
		return
	AudioManager.play_sfx_global(get_tree(), "bow")
	var arrow := arrow_scene.instantiate() as ArrowProjectile
	if arrow == null:
		return
	arrow.shooter = self
	get_tree().current_scene.add_child(arrow)

	var cam_forward := -camera.global_transform.basis.z.normalized()
	var muzzle_pos := bow_muzzle.global_position
	var aim_point := camera.global_position + cam_forward * 35.0
	arrow.global_position = muzzle_pos
	arrow.look_at(aim_point, Vector3.UP)


func _find_closest_interactable() -> Node:
	var best_node: Node = null
	var best_dist := INF
	for area in _nearby_areas:
		if not is_instance_valid(area) or not area.monitoring:
			continue
		var candidate: Node = area
		if area.get_parent() != null and area.get_parent().is_in_group("room_interactable"):
			candidate = area.get_parent()
		elif not area.is_in_group("room_interactable"):
			continue
		var d := global_position.distance_to(area.global_position)
		if d < best_dist:
			best_dist = d
			best_node = candidate
	return best_node


func _on_area_entered(area: Area3D) -> void:
	if not _nearby_areas.has(area):
		_nearby_areas.append(area)


func _on_area_exited(area: Area3D) -> void:
	_nearby_areas.erase(area)
"""

GD_DUNGEON_ROOM = r"""
extends Node3D
class_name DungeonRoom

## Reusable base controller shared by StartRoom and all 5 themed challenge rooms.
## Handles 20m x 20m doorway seals, ExitLockGate unlocking, capsule asset swap hooks,
## and standalone JSON loading when a room scene is tested directly.

@export_enum(
	"start",
	"monster_arena",
	"treasure_chamber",
	"ancient_trial",
	"archers_trial",
	"boss_chamber"
) var room_kind: String = "monster_arena"
@export var custom_guardian_model: PackedScene
@export var standalone_json_path: String = "res://data/questions.json"

var room_index: int = 0
var grid_coord: Vector2i = Vector2i.ZERO
var question_data: Dictionary = {}
var is_cleared: bool = false

signal room_cleared(room: DungeonRoom)
signal exit_portal_entered
signal status_message(text: String)
signal damage_player_requested(amount: int)
signal reward_player_requested(heal_amount: int, score_amount: int)

@onready var door_seals: Node3D = get_node_or_null("DoorSeals")
@onready var exit_lock_gate: CSGBox3D = get_node_or_null("ExitLockGate")
@onready var guardian: Node = get_node_or_null("ChallengeGuardian")
@onready var exit_portal: Area3D = get_node_or_null("ExitPortal")


func _ready() -> void:
	if guardian != null and custom_guardian_model != null:
		var placeholder := guardian.get_node_or_null("VisualPlaceholder")
		if placeholder != null:
			for c in placeholder.get_children():
				c.queue_free()
			placeholder.add_child(custom_guardian_model.instantiate())

	if exit_portal != null:
		exit_portal.body_entered.connect(_on_exit_portal_body_entered)

	# Allow standalone F6 testing of any individual room scene using JSON data
	if question_data.is_empty() and room_kind != "start":
		var loader := QuestionDataLoader.new()
		var q := loader.get_first_question_for_room_type(room_kind, standalone_json_path)
		if not q.is_empty():
			assign_question(q, 1)


func configure_open_sides(open_dirs: Array[Vector2i], exit_dir: Vector2i = Vector2i.ZERO) -> void:
	if door_seals != null:
		var dir_to_node: Dictionary = {
			Vector2i(0, -1): "SealNorth",
			Vector2i(0, 1): "SealSouth",
			Vector2i(1, 0): "SealEast",
			Vector2i(-1, 0): "SealWest",
		}
		for raw_dir: Variant in dir_to_node.keys():
			var dir_vec: Vector2i = raw_dir as Vector2i
			var seal := door_seals.get_node_or_null(str(dir_to_node[dir_vec])) as CSGBox3D
			if seal == null:
				continue
			var is_open: bool = open_dirs.has(dir_vec)
			seal.visible = not is_open
			seal.use_collision = not is_open

	# Align the room's ExitLockGate with the outgoing doorway (20m room walls at +/-9.7)
	if exit_lock_gate != null and exit_dir != Vector2i.ZERO:
		if exit_dir == Vector2i(0, -1):
			exit_lock_gate.position = Vector3(0, 1.55, -9.35)
			exit_lock_gate.rotation_degrees.y = 0.0
		elif exit_dir == Vector2i(0, 1):
			exit_lock_gate.position = Vector3(0, 1.55, 9.35)
			exit_lock_gate.rotation_degrees.y = 0.0
		elif exit_dir == Vector2i(1, 0):
			exit_lock_gate.position = Vector3(9.35, 1.55, 0)
			exit_lock_gate.rotation_degrees.y = 90.0
		elif exit_dir == Vector2i(-1, 0):
			exit_lock_gate.position = Vector3(-9.35, 1.55, 0)
			exit_lock_gate.rotation_degrees.y = 90.0


func assign_question(q_data: Dictionary, idx: int) -> void:
	room_index = idx
	question_data = q_data
	if guardian != null:
		guardian.set_meta("room_ref", self)
		guardian.set_meta("question_data", q_data)
	_on_question_assigned()


func _on_question_assigned() -> void:
	pass


func handle_player_interaction(_target: Node, _player: PlayerController) -> void:
	pass


func mark_cleared() -> void:
	if is_cleared:
		return
	is_cleared = true
	if exit_lock_gate != null:
		exit_lock_gate.visible = false
		exit_lock_gate.use_collision = false
	if guardian != null:
		var label := guardian.get_node_or_null("PromptLabel") as Label3D
		if label != null:
			label.text = "Boss Vanquished! Enter Exit Portal!"
	if exit_portal != null:
		exit_portal.visible = true
		exit_portal.monitoring = true
	room_cleared.emit(self)


func _on_exit_portal_body_entered(body: Node3D) -> void:
	if is_cleared and body is PlayerController:
		exit_portal_entered.emit()
"""

GD_MONSTER_ARENA_ROOM = r"""
extends DungeonRoom
class_name MonsterArenaRoom

## Room 1: Monster Arena - Challenging Pursuit Boss & Match the Following.
## The Arena Beast actively follows the player, telegraphs dash lunges & shockwave slams,
## and enrages below 50% HP. Left Click (or [F]) to strike/shoot and [Shift] to dodge-dash!
## Defeat it -> pick up the Knowledge Orb [E] -> place into matching answer hole [E].

enum BeastState { CHASE, TELEGRAPH_LUNGE, LUNGING, TELEGRAPH_SLAM, RECOVER }

@export var monster_max_hp: int = 150
@export var chase_speed: float = 4.6
@export var lunge_speed: float = 15.5
@export var contact_damage: int = 10
@export var lunge_damage: int = 18
@export var slam_damage: int = 16
@export var wrong_match_penalty: int = 15

var monster_hp: int = 150
var monster_defeated: bool = false
var orb_picked_up: bool = false
var _state: BeastState = BeastState.CHASE
var _state_timer: float = 0.0
var _lunge_cd: float = 2.2
var _slam_cd: float = 3.2
var _hurt_timer: float = 0.0
var _enraged_announced: bool = false
var _lunge_dir: Vector3 = Vector3.FORWARD
var _knockback_vel: Vector3 = Vector3.ZERO
var _sprite: AnimatedSprite3D = null

@onready var clue_banner: Label3D = $ClueBanner
@onready var monster_body: CharacterBody3D = $ArenaMonster
@onready var monster_visual: Node3D = $ArenaMonster/VisualPlaceholder
@onready var telegraph_ring: MeshInstance3D = $ArenaMonster/TelegraphRing
@onready var monster_hitbox: Area3D = $ArenaMonster/HitZone
@onready var monster_label: Label3D = $ArenaMonster/MonsterLabel
@onready var dropped_orb: Area3D = $DroppedOrb
@onready var holes_root: Node3D = $AnswerHoles


func _ready() -> void:
	room_kind = "monster_arena"
	monster_hp = monster_max_hp
	monster_body.set_meta("room_ref", self)
	monster_hitbox.set_meta("room_ref", self)
	dropped_orb.set_meta("room_ref", self)
	if custom_guardian_model == null and monster_visual != null:
		_sprite = AnimatedSpriteFactory.attach_sprite_to(monster_visual, "arena_monster", 0.028, 1.25)
	_refresh_monster_label("")
	super._ready()


func _physics_process(delta: float) -> void:
	if monster_defeated or not is_instance_valid(monster_body):
		return

	if _hurt_timer > 0.0:
		_hurt_timer -= delta
	if _lunge_cd > 0.0:
		_lunge_cd -= delta
	if _slam_cd > 0.0:
		_slam_cd -= delta

	var player := get_tree().get_first_node_in_group("player") as PlayerController
	if player == null or player.input_locked:
		monster_body.velocity = Vector3.ZERO
		return

	var to_player := player.global_position - monster_body.global_position
	to_player.y = 0.0
	var dist := to_player.length()
	var dir_to_player := to_player.normalized() if dist > 0.05 else Vector3.FORWARD
	var enraged := monster_hp <= int(monster_max_hp * 0.5)
	var speed_mult := 1.35 if enraged else 1.0

	if _sprite != null and is_instance_valid(_sprite):
		_sprite.flip_h = dir_to_player.x < 0.0
		if enraged:
			_sprite.modulate = Color(1.0, 0.52, 0.72, 1.0)
			monster_visual.scale = Vector3(1.14, 1.14, 1.14)

	match _state:
		BeastState.CHASE:
			telegraph_ring.visible = false
			monster_body.velocity = dir_to_player * (chase_speed * speed_mult) + _knockback_vel
			if _hurt_timer <= 0.0 and _sprite != null:
				_sprite.play("walk")

			if dist <= 1.45:
				if player.try_combat_damage(contact_damage, dir_to_player):
					status_message.emit("Arena Beast struck you for -%d HP! Use [Shift] to dodge!" % contact_damage)
			elif _slam_cd <= 0.0 and dist <= 3.35:
				_state = BeastState.TELEGRAPH_SLAM
				_state_timer = 0.52 if enraged else 0.65
				telegraph_ring.visible = true
				telegraph_ring.scale = Vector3(0.25, 1.0, 0.25)
				AudioManager.play_sfx_global(get_tree(), "telegraph")
				if _sprite != null:
					_sprite.play("telegraph")
				_refresh_monster_label("!! SLAM INCOMING !!")
			elif _lunge_cd <= 0.0 and dist <= 7.4 and dist >= 2.2:
				_state = BeastState.TELEGRAPH_LUNGE
				_state_timer = 0.42 if enraged else 0.54
				_lunge_dir = dir_to_player
				telegraph_ring.visible = true
				telegraph_ring.scale = Vector3(0.55, 1.0, 0.55)
				AudioManager.play_sfx_global(get_tree(), "telegraph")
				if _sprite != null:
					_sprite.play("telegraph")
				_refresh_monster_label("!! LUNGE INCOMING !!")

		BeastState.TELEGRAPH_LUNGE:
			_state_timer -= delta
			monster_body.velocity = _knockback_vel * 0.4
			var pulse := 0.55 + 0.2 * absf(sin(_state_timer * 18.0))
			telegraph_ring.scale = Vector3(pulse, 1.0, pulse)
			if _state_timer <= 0.0:
				_state = BeastState.LUNGING
				_state_timer = 0.36
				_lunge_cd = 1.65 if enraged else 2.4
				telegraph_ring.visible = false
				AudioManager.play_sfx_global(get_tree(), "lunge")
				if _sprite != null:
					_sprite.play("attack")
				_refresh_monster_label("")

		BeastState.LUNGING:
			_state_timer -= delta
			monster_body.velocity = _lunge_dir * (lunge_speed * speed_mult)
			if dist <= 1.85:
				if player.try_combat_damage(lunge_damage, _lunge_dir):
					status_message.emit("Arena Beast lunged for -%d HP! Dodge with [Shift]!" % lunge_damage)
			if _state_timer <= 0.0:
				_state = BeastState.RECOVER
				_state_timer = 0.38 if enraged else 0.55

		BeastState.TELEGRAPH_SLAM:
			_state_timer -= delta
			monster_body.velocity = _knockback_vel * 0.25
			var total_windup := 0.52 if enraged else 0.65
			var prog := clampf(1.0 - (_state_timer / total_windup), 0.15, 1.05)
			telegraph_ring.scale = Vector3(prog, 1.0, prog)
			if _state_timer <= 0.0:
				telegraph_ring.visible = false
				AudioManager.play_sfx_global(get_tree(), "slam")
				if _sprite != null:
					_sprite.play("attack")
				if dist <= 3.65:
					if player.try_combat_damage(slam_damage, dir_to_player):
						status_message.emit("Shockwave Slam hit for -%d HP!" % slam_damage)
				_slam_cd = 2.35 if enraged else 3.4
				_state = BeastState.RECOVER
				_state_timer = 0.45 if enraged else 0.65
				_refresh_monster_label("")

		BeastState.RECOVER:
			_state_timer -= delta
			monster_body.velocity = _knockback_vel
			if _hurt_timer <= 0.0 and _sprite != null:
				_sprite.play("idle")
			if _state_timer <= 0.0:
				_state = BeastState.CHASE

	_knockback_vel = _knockback_vel.move_toward(Vector3.ZERO, 26.0 * delta)
	monster_body.move_and_slide()
	monster_body.position.x = clampf(monster_body.position.x, -8.3, 8.3)
	monster_body.position.z = clampf(monster_body.position.z, -8.3, 8.3)


func _on_question_assigned() -> void:
	var clue := str(question_data.get("match_prompt", question_data.get("prompt", "Match the concept")))
	clue_banner.text = "ROOM %d · MONSTER ARENA (MATCH)\nClue: %s\n1) Left Click to Defeat Beast  2) Take Orb [E]  3) Place in Hole [E]" % [
		room_index, clue
	]

	var hole_options: Array[String] = []
	var match_pairs = question_data.get("match_pairs", [])
	if match_pairs is Array and match_pairs.size() >= 3:
		for p in match_pairs:
			if p is Dictionary:
				hole_options.append(str(p.get("term", "")))
	else:
		var raw_choices = question_data.get("choices", [])
		for c in raw_choices:
			hole_options.append(str(c))

	while hole_options.size() < 3:
		hole_options.append("Option %d" % (hole_options.size() + 1))

	for i in range(3):
		var hole := holes_root.get_node_or_null("Hole%d" % i) as Area3D
		if hole == null:
			continue
		var label_text := str(hole_options[i])
		hole.set_meta("room_ref", self)
		hole.set_meta("hole_term", label_text)
		var lbl := hole.get_node_or_null("HoleLabel") as Label3D
		if lbl != null:
			lbl.text = label_text


func _refresh_monster_label(warning: String) -> void:
	if monster_label == null:
		return
	var phase := "ENRAGED · " if monster_hp <= int(monster_max_hp * 0.5) else ""
	var suffix := ("\n%s" % warning) if not warning.is_empty() else "\n[Left Click / F] Strike · [Shift] Dodge"
	monster_label.text = "%sArena Beast · HP %d/%d%s" % [phase, monster_hp, monster_max_hp, suffix]


func damage_monster(amount: int, attacker_pos: Vector3 = Vector3.INF) -> void:
	if monster_defeated or is_cleared:
		return
	monster_hp = maxi(0, monster_hp - amount)
	_hurt_timer = 0.22
	AudioManager.play_sfx_global(get_tree(), "hit")
	if _sprite != null and is_instance_valid(_sprite):
		_sprite.play("hurt")
	if attacker_pos != Vector3.INF:
		var away := monster_body.global_position - attacker_pos
		away.y = 0.0
		if away.length() > 0.05:
			_knockback_vel = away.normalized() * 6.5

	if not _enraged_announced and monster_hp > 0 and monster_hp <= int(monster_max_hp * 0.5):
		_enraged_announced = true
		status_message.emit("Arena Beast ENRAGED! Watch out for faster lunges and slams!")
	else:
		status_message.emit("Hit Arena Beast! (%d / %d HP left)" % [monster_hp, monster_max_hp])

	_refresh_monster_label("")
	if monster_hp <= 0:
		_on_monster_defeated()


func _on_monster_defeated() -> void:
	monster_defeated = true
	telegraph_ring.visible = false
	var drop_pos := monster_body.position
	monster_body.visible = false
	monster_body.process_mode = Node.PROCESS_MODE_DISABLED
	var col := monster_body.get_node_or_null("CollisionShape3D") as CollisionShape3D
	if col != null:
		col.disabled = true
	monster_hitbox.monitoring = false

	dropped_orb.position = Vector3(drop_pos.x, 0.8, drop_pos.z)
	dropped_orb.visible = true
	dropped_orb.monitoring = true
	AudioManager.play_sfx_global(get_tree(), "correct")
	status_message.emit("Beast defeated! Press [E] near the Knowledge Orb to pick it up.")


func handle_player_interaction(target: Node, player: PlayerController) -> void:
	if is_cleared:
		return
	if target == monster_body or target == monster_hitbox:
		damage_monster(25, player.global_position)
	elif target == dropped_orb and monster_defeated and not orb_picked_up:
		orb_picked_up = true
		dropped_orb.visible = false
		dropped_orb.monitoring = false
		player.pick_up_orb({"term": str(question_data.get("answer", ""))})
		AudioManager.play_sfx_global(get_tree(), "pickup")
		status_message.emit("Picked up the Knowledge Orb! Walk to the matching hole and press [E].")
	elif target.is_in_group("answer_hole"):
		if not player.has_carried_orb():
			status_message.emit("Defeat the monster and pick up the Knowledge Orb first!")
			return
		var chosen := str(target.get_meta("hole_term", "")).strip_edges().to_lower()
		var expected := str(question_data.get("answer", "")).strip_edges().to_lower()
		if chosen == expected:
			player.clear_carried_orb()
			var hole_mesh := target.get_node_or_null("HoleMesh") as MeshInstance3D
			if hole_mesh != null:
				var ok_mat := StandardMaterial3D.new()
				ok_mat.albedo_color = Color(0.2, 0.88, 0.45, 1)
				ok_mat.emission_enabled = true
				ok_mat.emission = Color(0.12, 0.72, 0.35, 1)
				hole_mesh.material_override = ok_mat
			clue_banner.text = "MATCH VERIFIED! Exit Unlocked!"
			reward_player_requested.emit(10, 120)
			AudioManager.play_sfx_global(get_tree(), "correct")
			status_message.emit("Correct match! %s" % str(question_data.get("explanation", "")))
			mark_cleared()
		else:
			player.clear_carried_orb()
			orb_picked_up = false
			dropped_orb.position = Vector3(0, 0.8, 0.8)
			dropped_orb.visible = true
			dropped_orb.monitoring = true
			AudioManager.play_sfx_global(get_tree(), "wrong")
			damage_player_requested.emit(wrong_match_penalty)
			status_message.emit("Wrong hole! Trap hit -%d HP. Pick up the orb again!" % wrong_match_penalty)
"""

GD_TREASURE_CHAMBER_ROOM = r"""
extends DungeonRoom
class_name TreasureChamberRoom

## Room 2: Treasure Chamber - Choose the Correct Chest.
## Open the chest matching the displayed question's answer. Wrong chests spring a trap!

@export var trap_damage: int = 15

var _opened_chests: Dictionary = {}

@onready var question_label: Label3D = $QuestionLectern/QuestionLabel
@onready var chests_root: Node3D = $Chests


func _ready() -> void:
	room_kind = "treasure_chamber"
	super._ready()


func _on_question_assigned() -> void:
	var prompt := str(question_data.get("prompt", "Choose the correct treasure chest!"))
	question_label.text = "ROOM %d · TREASURE CHAMBER\n%s\nWalk up to a chest and press [E] to open it." % [
		room_index, prompt
	]
	var raw_choices = question_data.get("choices", [])
	var options: Array[String] = []
	if raw_choices is Array:
		for c in raw_choices:
			options.append(str(c))
	while options.size() < 4:
		options.append("Chest %d" % (options.size() + 1))

	for i in range(4):
		var chest := chests_root.get_node_or_null("Chest%d" % i) as StaticBody3D
		if chest == null:
			continue
		var choice_str := str(options[i])
		chest.set_meta("room_ref", self)
		chest.set_meta("chest_choice", choice_str)
		var lbl := chest.get_node_or_null("ChoiceLabel") as Label3D
		if lbl != null:
			lbl.text = "%s\n[E] Open" % choice_str


func handle_player_interaction(target: Node, _player: PlayerController) -> void:
	if is_cleared or not target.is_in_group("treasure_chest"):
		return
	var chest_name := target.name
	if _opened_chests.has(chest_name):
		status_message.emit("That chest is already opened.")
		return
	_opened_chests[chest_name] = true
	AudioManager.play_sfx_global(get_tree(), "chest_open")

	var lid_pivot := target.get_node_or_null("LidPivot") as Node3D
	if lid_pivot != null:
		lid_pivot.rotation_degrees.x = -72.0

	var picked := str(target.get_meta("chest_choice", "")).strip_edges().to_lower()
	var expected := str(question_data.get("answer", "")).strip_edges().to_lower()
	var lbl := target.get_node_or_null("ChoiceLabel") as Label3D

	if picked == expected:
		if lbl != null:
			lbl.text = "TREASURE FOUND!"
		question_label.text = "CORRECT CHEST OPENED! Exit Unlocked!"
		AudioManager.play_sfx_global(get_tree(), "correct")
		reward_player_requested.emit(20, 150)
		status_message.emit("Treasure claimed (+20 HP, +150 Score)! %s" % str(question_data.get("explanation", "")))
		mark_cleared()
	else:
		if lbl != null:
			lbl.text = "TRAP! (-%d HP)" % trap_damage
		AudioManager.play_sfx_global(get_tree(), "wrong")
		damage_player_requested.emit(trap_damage)
		status_message.emit("Trap sprung! -%d HP. Try another chest!" % trap_damage)
"""

GD_ANCIENT_TRIAL_ROOM = r"""
extends DungeonRoom
class_name AncientTrialRoom

## Room 3: Ancient Trial - Solve the Sequence.
## Activate the floor pressure plates in exact order. Wrong steps deal damage and reset.

@export var penalty_damage: int = 10

var _expected_sequence: Array[String] = []
var _activated_indices: Array[int] = []
var _is_resetting: bool = false

@onready var sequence_label: Label3D = $RuneAltar/SequenceLabel
@onready var plates_root: Node3D = $PressurePlates


func _ready() -> void:
	room_kind = "ancient_trial"
	for i in range(4):
		var plate := plates_root.get_node_or_null("Plate%d" % i) as Area3D
		if plate != null:
			plate.body_entered.connect(_on_plate_body_entered.bind(i, plate))
	super._ready()


func _on_question_assigned() -> void:
	_expected_sequence.clear()
	_activated_indices.clear()

	var raw_seq: Variant = question_data.get("sequence_steps", [])
	if raw_seq is Array and (raw_seq as Array).size() > 0:
		for item in (raw_seq as Array):
			_expected_sequence.append(str(item))
	else:
		var ans_val: Variant = question_data.get("answer", "")
		if ans_val is Array and (ans_val as Array).size() > 0:
			for item in (ans_val as Array):
				_expected_sequence.append(str(item))
		elif str(ans_val) != "":
			_expected_sequence.append(str(ans_val))

	var display_terms: Array[String] = []
	var raw_choices = question_data.get("choices", [])
	if raw_choices is Array and raw_choices.size() > 0:
		for c in raw_choices:
			display_terms.append(str(c))
	else:
		display_terms = _expected_sequence.duplicate()

	for i in range(4):
		var plate := plates_root.get_node_or_null("Plate%d" % i) as Area3D
		if plate == null:
			continue
		if i < display_terms.size():
			plate.visible = true
			plate.monitoring = true
			plate.set_meta("plate_term", display_terms[i])
			var lbl := plate.get_node_or_null("PlateLabel") as Label3D
			if lbl != null:
				lbl.text = display_terms[i]
			_set_plate_color(plate, Color(0.28, 0.42, 0.48, 1), false)
		else:
			plate.visible = false
			plate.monitoring = false

	_refresh_altar_label()


func _refresh_altar_label() -> void:
	var prompt := str(question_data.get("prompt", "Activate the plates in order!"))
	sequence_label.text = "ROOM %d · ANCIENT TRIAL\n%s\nProgress: %d / %d" % [
		room_index, prompt, _activated_indices.size(), maxi(1, _expected_sequence.size())
	]


func _on_plate_body_entered(body: Node3D, plate_idx: int, plate: Area3D) -> void:
	if is_cleared or _is_resetting or not (body is PlayerController):
		return
	if _activated_indices.has(plate_idx):
		return

	var stepped_term := str(plate.get_meta("plate_term", "")).strip_edges().to_lower()
	var step_idx := _activated_indices.size()
	if step_idx >= _expected_sequence.size():
		return
	var expected_term := _expected_sequence[step_idx].strip_edges().to_lower()

	if stepped_term == expected_term:
		_activated_indices.append(plate_idx)
		_set_plate_color(plate, Color(0.18, 0.88, 0.45, 1), true)
		_refresh_altar_label()
		AudioManager.play_sfx_global(get_tree(), "rune_step")
		status_message.emit("Rune %d/%d activated!" % [_activated_indices.size(), _expected_sequence.size()])
		if _activated_indices.size() >= _expected_sequence.size():
			sequence_label.text = "SEQUENCE COMPLETE! Exit Unlocked!"
			AudioManager.play_sfx_global(get_tree(), "correct")
			reward_player_requested.emit(10, 140)
			status_message.emit("Ancient Trial solved! %s" % str(question_data.get("explanation", "")))
			mark_cleared()
	else:
		_is_resetting = true
		_set_plate_color(plate, Color(0.92, 0.2, 0.22, 1), true)
		AudioManager.play_sfx_global(get_tree(), "wrong")
		damage_player_requested.emit(penalty_damage)
		status_message.emit("Wrong sequence! Puzzle reset (-%d HP)." % penalty_damage)
		await get_tree().create_timer(0.65).timeout
		_activated_indices.clear()
		for i in range(4):
			var p := plates_root.get_node_or_null("Plate%d" % i) as Area3D
			if p != null and p.visible:
				_set_plate_color(p, Color(0.28, 0.42, 0.48, 1), false)
		_refresh_altar_label()
		_is_resetting = false


func _set_plate_color(plate: Area3D, col: Color, glow: bool) -> void:
	var mesh_node := plate.get_node_or_null("PlateMesh") as MeshInstance3D
	if mesh_node == null:
		return
	var mat := StandardMaterial3D.new()
	mat.albedo_color = col
	mat.emission_enabled = glow
	if glow:
		mat.emission = col
	mesh_node.material_override = mat
"""

GD_ARCHERS_TRIAL_ROOM = r"""
extends DungeonRoom
class_name ArchersTrialRoom

## Room 4: Archer's Trial - Hit the Correct Answer.
## Shoot the target corresponding to the correct answer using your bow [F / Left Click].

@export var penalty_damage: int = 12

@onready var range_banner: Label3D = $RangeBanner
@onready var targets_root: Node3D = $Targets


func _ready() -> void:
	room_kind = "archers_trial"
	super._ready()


func _on_question_assigned() -> void:
	var prompt := str(question_data.get("prompt", "Hit the target with the right answer!"))
	range_banner.text = "ROOM %d · ARCHER'S TRIAL\n%s\nAim crosshair (+) and press [F] or Left Click to shoot!" % [
		room_index, prompt
	]
	var raw_choices = question_data.get("choices", [])
	var options: Array[String] = []
	if raw_choices is Array:
		for c in raw_choices:
			options.append(str(c))
	while options.size() < 4:
		options.append("Target %d" % (options.size() + 1))

	for i in range(4):
		var target := targets_root.get_node_or_null("Target%d" % i) as Area3D
		if target == null:
			continue
		target.set_meta("room_ref", self)
		target.set_meta("choice_text", options[i])
		var lbl := target.get_node_or_null("TargetLabel") as Label3D
		if lbl != null:
			lbl.text = options[i]


func on_target_hit_by_arrow(target_area: Area3D) -> void:
	if is_cleared:
		return
	var hit_text := str(target_area.get_meta("choice_text", "")).strip_edges().to_lower()
	var expected := str(question_data.get("answer", "")).strip_edges().to_lower()
	var board := target_area.get_node_or_null("TargetBoard") as MeshInstance3D

	if hit_text == expected:
		if board != null:
			var ok_mat := StandardMaterial3D.new()
			ok_mat.albedo_color = Color(0.2, 0.9, 0.45, 1)
			board.material_override = ok_mat
		range_banner.text = "BULLSEYE! Exit Unlocked!"
		AudioManager.play_sfx_global(get_tree(), "correct")
		reward_player_requested.emit(10, 150)
		status_message.emit("Bullseye! %s" % str(question_data.get("explanation", "")))
		mark_cleared()
	else:
		if board != null:
			var bad_mat := StandardMaterial3D.new()
			bad_mat.albedo_color = Color(0.92, 0.25, 0.25, 1)
			board.material_override = bad_mat
		AudioManager.play_sfx_global(get_tree(), "wrong")
		damage_player_requested.emit(penalty_damage)
		status_message.emit("Incorrect target hit! Penalty -%d HP. Aim again!" % penalty_damage)
"""

GD_BOSS_CHAMBER_ROOM = r"""
extends DungeonRoom
class_name BossChamberRoom

## Room 5: Guardian's Chamber - Boss Battle.
## Presents multi-round questions; correct answers damage the Boss, wrong answers
## trigger a Boss counterattack until Boss HP reaches 0.

var boss_max_hp: int = 3
var boss_hp: int = 3
var rounds: Array[Dictionary] = []
var _boss_sprite: AnimatedSprite3D = null

@onready var prompt_label: Label3D = $ChallengeGuardian/PromptLabel


func _ready() -> void:
	room_kind = "boss_chamber"
	super._ready()
	if custom_guardian_model == null and guardian != null:
		var vis := guardian.get_node_or_null("VisualPlaceholder") as Node3D
		if vis != null:
			_boss_sprite = AnimatedSpriteFactory.attach_sprite_to(vis, "boss_guardian", 0.034, 1.55)


func _on_question_assigned() -> void:
	rounds.clear()
	var raw_rounds = question_data.get("boss_rounds", [])
	if raw_rounds is Array and raw_rounds.size() > 0:
		for r in raw_rounds:
			if r is Dictionary:
				rounds.append(r)
	if rounds.is_empty():
		rounds.append({
			"prompt": str(question_data.get("prompt", "Final Boss Trial")),
			"choices": question_data.get("choices", []),
			"answer": question_data.get("answer", ""),
			"explanation": question_data.get("explanation", ""),
		})

	boss_max_hp = rounds.size()
	boss_hp = boss_max_hp
	if prompt_label != null:
		prompt_label.text = "ROOM %d · BOSS GUARDIAN (HP %d/%d)\nPress [E] to Engage!" % [
			room_index, boss_hp, boss_max_hp
		]


func get_active_round() -> Dictionary:
	var idx := mini(boss_max_hp - boss_hp, rounds.size() - 1)
	return rounds[maxi(0, idx)]


func apply_boss_hit() -> bool:
	boss_hp = maxi(0, boss_hp - 1)
	AudioManager.play_sfx_global(get_tree(), "hit")
	if _boss_sprite != null and is_instance_valid(_boss_sprite):
		_boss_sprite.play("hurt")
	if prompt_label != null:
		prompt_label.text = "ROOM %d · BOSS GUARDIAN (HP %d/%d)\nPress [E] to Engage!" % [
			room_index, boss_hp, boss_max_hp
		]
	reward_player_requested.emit(5, 100)
	if boss_hp <= 0:
		if guardian != null:
			var col := guardian.get_node_or_null("CollisionShape3D") as CollisionShape3D
			if col != null:
				col.disabled = true
			var vis := guardian.get_node_or_null("VisualPlaceholder") as Node3D
			if vis != null:
				vis.visible = false
		AudioManager.play_sfx_global(get_tree(), "victory")
		mark_cleared()
		return true
	return false


func trigger_boss_counterattack() -> void:
	if _boss_sprite != null and is_instance_valid(_boss_sprite):
		_boss_sprite.play("attack")
	AudioManager.play_sfx_global(get_tree(), "wrong")
	damage_player_requested.emit(20)
"""

GD_DUNGEON_GENERATOR = r"""
extends Node3D
class_name DungeonGenerator

## Procedurally assembles a 3D dungeon whose room count scales directly with
## the number of validated JSON questions, routing each question to its themed
## room scene (Monster Arena, Treasure Chamber, Ancient Trial, Archer's Trial,
## and Boss Chamber) while verifying 100% connectivity via BFS.

const ROOM_SPACING: float = 20.0
const CARDINAL_DIRS: Array[Vector2i] = [
	Vector2i(0, -1), # North
	Vector2i(1, 0),  # East
	Vector2i(-1, 0), # West
	Vector2i(0, 1),  # South
]

@export var start_room_scene: PackedScene
@export var monster_arena_scene: PackedScene
@export var treasure_chamber_scene: PackedScene
@export var ancient_trial_scene: PackedScene
@export var archers_trial_scene: PackedScene
@export var boss_chamber_scene: PackedScene
@export var seed_value: int = 42

var spawned_rooms: Array[DungeonRoom] = []
var start_spawn_position: Vector3 = Vector3(0.0, 0.25, 4.5)
var connectivity_verified: bool = false


func generate_from_questions(
	questions: Array,
	new_seed: int = seed_value,
	force_random_rooms: bool = false
) -> Dictionary:
	seed_value = new_seed
	clear_dungeon()

	var total_questions: int = questions.size()
	var total_rooms: int = 1 + maxi(1, total_questions) # StartRoom + 1 room per generated question (final = BossChamber)
	var layout: Dictionary = _build_connected_grid_path(total_rooms, seed_value)
	var coords: Array[Vector2i] = layout["coords"] as Array[Vector2i]
	var edges: Dictionary = layout["edges"] as Dictionary
	connectivity_verified = _verify_bfs_reachability(coords, edges)

	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = seed_value + 7919
	var pool_scenes: Array[PackedScene] = [
		monster_arena_scene,
		treasure_chamber_scene,
		ancient_trial_scene,
		archers_trial_scene,
	]
	var random_scenes: Array[PackedScene] = _build_random_challenge_scenes(
		maxi(0, coords.size() - 2),
		pool_scenes,
		rng
	)

	for i: int in range(coords.size()):
		var coord: Vector2i = coords[i]
		var scene_to_spawn: PackedScene = monster_arena_scene
		var q_data: Dictionary = {}

		if i == 0:
			scene_to_spawn = start_room_scene
		else:
			var q_idx: int = mini(i - 1, maxi(0, total_questions - 1))
			if total_questions > 0 and questions[q_idx] is Dictionary:
				q_data = questions[q_idx] as Dictionary
			if i == coords.size() - 1:
				scene_to_spawn = boss_chamber_scene
			else:
				var fallback_scene: PackedScene = random_scenes[i - 1]
				if force_random_rooms:
					scene_to_spawn = fallback_scene
				else:
					var r_type: String = str(q_data.get("room_type", ""))
					scene_to_spawn = _resolve_scene_for_type(r_type, fallback_scene)

		var room: DungeonRoom = scene_to_spawn.instantiate() as DungeonRoom
		room.name = "Room_%02d_%s" % [i, room.room_kind]
		room.grid_coord = coord
		room.position = Vector3(coord.x * ROOM_SPACING, 0.0, coord.y * ROOM_SPACING)
		add_child(room)

		var open_dirs: Array[Vector2i] = []
		if edges.has(coord):
			open_dirs = edges[coord] as Array[Vector2i]
		var exit_dir: Vector2i = Vector2i.ZERO
		if i < coords.size() - 1:
			exit_dir = coords[i + 1] - coord
		room.configure_open_sides(open_dirs, exit_dir)

		if i == 0:
			var spawn_marker: Marker3D = room.get_node_or_null("SpawnPoint") as Marker3D
			if spawn_marker != null:
				start_spawn_position = spawn_marker.global_position
		elif not q_data.is_empty():
			room.assign_question(q_data, i)

		spawned_rooms.append(room)

	return {
		"seed": seed_value,
		"room_count": spawned_rooms.size(),
		"question_count": total_questions,
		"connectivity_verified": connectivity_verified,
		"spawn_position": start_spawn_position,
	}


func _build_random_challenge_scenes(
	needed: int,
	pool: Array[PackedScene],
	rng: RandomNumberGenerator
) -> Array[PackedScene]:
	var result: Array[PackedScene] = []
	while result.size() < needed:
		var batch: Array[PackedScene] = pool.duplicate()
		for j: int in range(batch.size() - 1, 0, -1):
			var k: int = rng.randi_range(0, j)
			var tmp: PackedScene = batch[j]
			batch[j] = batch[k]
			batch[k] = tmp
		if not result.is_empty() and batch.size() > 1 and batch[0] == result[result.size() - 1]:
			var swap_tmp: PackedScene = batch[0]
			batch[0] = batch[1]
			batch[1] = swap_tmp
		for sc: PackedScene in batch:
			if result.size() < needed:
				result.append(sc)
	return result


func _resolve_scene_for_type(room_type: String, fallback_scene: PackedScene) -> PackedScene:
	match room_type:
		"monster_arena":
			return monster_arena_scene
		"treasure_chamber":
			return treasure_chamber_scene
		"ancient_trial":
			return ancient_trial_scene
		"archers_trial":
			return archers_trial_scene
		"boss_chamber":
			return boss_chamber_scene
		_:
			return fallback_scene


func clear_dungeon() -> void:
	for room in spawned_rooms:
		if is_instance_valid(room):
			room.queue_free()
	spawned_rooms.clear()
	connectivity_verified = false


func _build_connected_grid_path(target_count: int, rng_seed: int) -> Dictionary:
	var rng := RandomNumberGenerator.new()
	rng.seed = rng_seed

	var coords: Array[Vector2i] = [Vector2i.ZERO]
	var occupied: Dictionary = {Vector2i.ZERO: true}
	var edges: Dictionary = {Vector2i.ZERO: [] as Array[Vector2i]}

	var stack: Array[Vector2i] = [Vector2i.ZERO]
	while coords.size() < target_count and stack.size() > 0:
		var current: Vector2i = stack[stack.size() - 1]
		var candidates: Array[Vector2i] = []
		for d: Vector2i in CARDINAL_DIRS:
			var nxt: Vector2i = current + d
			if not occupied.has(nxt):
				candidates.append(nxt)

		if candidates.is_empty():
			stack.pop_back()
			continue

		var chosen: Vector2i = candidates[rng.randi_range(0, candidates.size() - 1)]
		var dir_vec: Vector2i = chosen - current
		occupied[chosen] = true
		coords.append(chosen)
		stack.append(chosen)

		if not edges.has(current):
			edges[current] = [] as Array[Vector2i]
		if not edges.has(chosen):
			edges[chosen] = [] as Array[Vector2i]
		(edges[current] as Array[Vector2i]).append(dir_vec)
		(edges[chosen] as Array[Vector2i]).append(-dir_vec)

	return {"coords": coords, "edges": edges}


func _verify_bfs_reachability(coords: Array[Vector2i], edges: Dictionary) -> bool:
	if coords.is_empty():
		return false
	var visited: Dictionary = {coords[0]: true}
	var queue: Array[Vector2i] = [coords[0]]
	while not queue.is_empty():
		var cur: Vector2i = queue[0]
		queue.remove_at(0)
		var dirs: Array[Vector2i] = []
		if edges.has(cur):
			dirs = edges[cur] as Array[Vector2i]
		for d: Vector2i in dirs:
			var nxt: Vector2i = cur + d
			if not visited.has(nxt):
				visited[nxt] = true
				queue.append(nxt)
	return visited.size() == coords.size()
"""

GD_MAIN_MENU_UI = r"""
extends CanvasLayer
class_name MainMenuUI

## Main Menu controller: FNF Purple/Yellow UI + Play -> Upload File (FileDialog) -> Generate Dungeon
## + Pixabay Music Loader (.mp3 / .ogg / .wav).

@onready var title_label: Label = $CenterBox/MenuPanel/Margin/RootVBox/TitlePanel/TitleLabel
@onready var title_panel: VBoxContainer = $CenterBox/MenuPanel/Margin/RootVBox/TitlePanel
@onready var upload_panel: VBoxContainer = $CenterBox/MenuPanel/Margin/RootVBox/UploadPanel
@onready var play_button: Button = $CenterBox/MenuPanel/Margin/RootVBox/TitlePanel/PlayButton
@onready var quick_button: Button = $CenterBox/MenuPanel/Margin/RootVBox/TitlePanel/QuickPlaceholderButton
@onready var load_audio_button: Button = $CenterBox/MenuPanel/Margin/RootVBox/TitlePanel/LoadAudioButton
@onready var audio_status_label: Label = $CenterBox/MenuPanel/Margin/RootVBox/TitlePanel/AudioStatusLabel
@onready var upload_file_button: Button = $CenterBox/MenuPanel/Margin/RootVBox/UploadPanel/UploadFileButton
@onready var back_button: Button = $CenterBox/MenuPanel/Margin/RootVBox/UploadPanel/BackButton
@onready var selected_file_label: Label = $CenterBox/MenuPanel/Margin/RootVBox/UploadPanel/SelectedFileLabel
@onready var status_label: Label = $CenterBox/MenuPanel/Margin/RootVBox/UploadPanel/StatusLabel
@onready var question_count_select: OptionButton = $CenterBox/MenuPanel/Margin/RootVBox/UploadPanel/QuestionCountRow/QuestionCountSelect
@onready var pdf_dialog: FileDialog = $PdfFileDialog
@onready var audio_dialog: FileDialog = $AudioFileDialog

var _pulse_time: float = 0.0

signal pdf_upload_requested(pdf_path: String, question_count: int)
signal quick_start_requested


func _ensure_nodes() -> void:
	if title_label == null:
		title_label = get_node_or_null("CenterBox/MenuPanel/Margin/RootVBox/TitlePanel/TitleLabel") as Label
	if title_panel == null:
		title_panel = get_node_or_null("CenterBox/MenuPanel/Margin/RootVBox/TitlePanel") as VBoxContainer
	if upload_panel == null:
		upload_panel = get_node_or_null("CenterBox/MenuPanel/Margin/RootVBox/UploadPanel") as VBoxContainer
	if play_button == null:
		play_button = get_node_or_null("CenterBox/MenuPanel/Margin/RootVBox/TitlePanel/PlayButton") as Button
	if quick_button == null:
		quick_button = get_node_or_null("CenterBox/MenuPanel/Margin/RootVBox/TitlePanel/QuickPlaceholderButton") as Button
	if load_audio_button == null:
		load_audio_button = get_node_or_null("CenterBox/MenuPanel/Margin/RootVBox/TitlePanel/LoadAudioButton") as Button
	if audio_status_label == null:
		audio_status_label = get_node_or_null("CenterBox/MenuPanel/Margin/RootVBox/TitlePanel/AudioStatusLabel") as Label
	if upload_file_button == null:
		upload_file_button = get_node_or_null("CenterBox/MenuPanel/Margin/RootVBox/UploadPanel/UploadFileButton") as Button
	if back_button == null:
		back_button = get_node_or_null("CenterBox/MenuPanel/Margin/RootVBox/UploadPanel/BackButton") as Button
	if selected_file_label == null:
		selected_file_label = get_node_or_null("CenterBox/MenuPanel/Margin/RootVBox/UploadPanel/SelectedFileLabel") as Label
	if status_label == null:
		status_label = get_node_or_null("CenterBox/MenuPanel/Margin/RootVBox/UploadPanel/StatusLabel") as Label
	if question_count_select == null:
		question_count_select = get_node_or_null("CenterBox/MenuPanel/Margin/RootVBox/UploadPanel/QuestionCountRow/QuestionCountSelect") as OptionButton
	if pdf_dialog == null:
		pdf_dialog = get_node_or_null("PdfFileDialog") as FileDialog
	if audio_dialog == null:
		audio_dialog = get_node_or_null("AudioFileDialog") as FileDialog


func _ready() -> void:
	_ensure_nodes()
	FnfTheme.apply_to_control(self)
	FnfTheme.style_primary_button(play_button)
	FnfTheme.style_primary_button(upload_file_button)
	if title_label != null:
		title_label.add_theme_font_size_override("font_size", 46)
		title_label.add_theme_constant_override("outline_size", 10)
		title_label.pivot_offset = Vector2(240, 28)

	if question_count_select != null and question_count_select.item_count == 0:
		question_count_select.add_item("Auto (AI Scales Rooms to PDF)", 0)
		question_count_select.add_item("3 Questions (4 Rooms)", 3)
		question_count_select.add_item("5 Questions (6 Rooms)", 5)
		question_count_select.add_item("8 Questions (9 Rooms)", 8)
		question_count_select.add_item("10 Questions (11 Rooms)", 10)
		question_count_select.select(0)
	if play_button != null:
		play_button.pressed.connect(_on_play_pressed)
	if quick_button != null:
		quick_button.pressed.connect(func():
			AudioManager.play_sfx_global(get_tree(), "ui_click")
			quick_start_requested.emit()
		)
	if load_audio_button != null:
		load_audio_button.pressed.connect(func():
			AudioManager.play_sfx_global(get_tree(), "ui_click")
			if audio_dialog != null:
				audio_dialog.popup_centered()
		)
	if upload_file_button != null:
		upload_file_button.pressed.connect(func():
			AudioManager.play_sfx_global(get_tree(), "ui_click")
			if pdf_dialog != null:
				pdf_dialog.popup_centered()
		)
	if back_button != null:
		back_button.pressed.connect(_on_back_pressed)
	if pdf_dialog != null:
		pdf_dialog.file_selected.connect(_on_pdf_selected)
	if audio_dialog != null:
		audio_dialog.file_selected.connect(_on_audio_selected)
	show_title()


func _process(delta: float) -> void:
	if not visible or title_label == null:
		return
	_pulse_time += delta * 4.2
	var s := 1.0 + 0.04 * absf(sin(_pulse_time))
	title_label.scale = Vector2(s, s)


func show_title() -> void:
	_ensure_nodes()
	visible = true
	if title_panel != null:
		title_panel.visible = true
	if upload_panel != null:
		upload_panel.visible = false
	if status_label != null:
		status_label.text = ""
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


func show_upload_step() -> void:
	_ensure_nodes()
	visible = true
	if title_panel != null:
		title_panel.visible = false
	if upload_panel != null:
		upload_panel.visible = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


func hide_menu() -> void:
	visible = false


func set_status(message: String) -> void:
	_ensure_nodes()
	if status_label != null:
		status_label.text = message


func _on_play_pressed() -> void:
	AudioManager.play_sfx_global(get_tree(), "ui_click")
	show_upload_step()


func _on_back_pressed() -> void:
	AudioManager.play_sfx_global(get_tree(), "ui_click")
	show_title()


func _on_pdf_selected(file_path: String) -> void:
	_ensure_nodes()
	var count_choice: int = 0
	if question_count_select != null and question_count_select.selected >= 0:
		count_choice = question_count_select.get_selected_id()
	if selected_file_label != null:
		selected_file_label.text = "Selected: %s" % file_path.get_file()
	if status_label != null:
		status_label.text = "Uploading PDF & randomly generating dungeon rooms..."
	pdf_upload_requested.emit(file_path, count_choice)


func _on_audio_selected(file_path: String) -> void:
	var mgr := get_tree().get_first_node_in_group("audio_manager") as AudioManager
	if mgr != null:
		var loaded_name := mgr.load_external_audio(file_path)
		if not loaded_name.is_empty() and audio_status_label != null:
			audio_status_label.text = "Pixabay Track Loaded: %s" % loaded_name
			AudioManager.play_sfx_global(get_tree(), "correct")
"""

GD_QUIZ_UI = r"""
extends CanvasLayer
class_name QuizUI

## Encounter modal used primarily by Guardian's Chamber (Boss Battle) with multi-round
## Boss HP vs Player HP combat, and generic modal fallback. Styled with FnfTheme.

@onready var header_label: Label = $CenterBox/ModalPanel/Margin/VBox/HeaderLabel
@onready var boss_hp_box: VBoxContainer = $CenterBox/ModalPanel/Margin/VBox/BossHPBox
@onready var boss_hp_label: Label = $CenterBox/ModalPanel/Margin/VBox/BossHPBox/BossHPLabel
@onready var boss_hp_bar: ProgressBar = $CenterBox/ModalPanel/Margin/VBox/BossHPBox/BossHPBar
@onready var player_hp_label: Label = $CenterBox/ModalPanel/Margin/VBox/BossHPBox/PlayerBattleHPLabel
@onready var player_hp_bar: ProgressBar = $CenterBox/ModalPanel/Margin/VBox/BossHPBox/PlayerBattleHPBar
@onready var prompt_label: Label = $CenterBox/ModalPanel/Margin/VBox/PromptLabel
@onready var choices_box: VBoxContainer = $CenterBox/ModalPanel/Margin/VBox/ChoicesBox
@onready var text_answer_box: VBoxContainer = $CenterBox/ModalPanel/Margin/VBox/TextAnswerBox
@onready var answer_input: LineEdit = $CenterBox/ModalPanel/Margin/VBox/TextAnswerBox/AnswerInput
@onready var submit_text_button: Button = $CenterBox/ModalPanel/Margin/VBox/TextAnswerBox/SubmitTextButton
@onready var feedback_label: RichTextLabel = $CenterBox/ModalPanel/Margin/VBox/FeedbackLabel
@onready var retry_boss_button: Button = $CenterBox/ModalPanel/Margin/VBox/ActionsRow/RetryBossButton
@onready var close_button: Button = $CenterBox/ModalPanel/Margin/VBox/ActionsRow/CloseButton

var _active_room: DungeonRoom = null
var _active_boss: BossChamberRoom = null
var _active_question: Dictionary = {}
var _player_ref: PlayerController = null

signal trial_passed(room: DungeonRoom)
signal boss_retry_requested(boss_room: BossChamberRoom)
signal modal_closed


func _ready() -> void:
	visible = false
	FnfTheme.apply_to_control(self)
	FnfTheme.style_primary_button(submit_text_button)
	header_label.add_theme_font_size_override("font_size", 24)
	submit_text_button.pressed.connect(_on_submit_text_pressed)
	answer_input.text_submitted.connect(func(_t): _on_submit_text_pressed())
	retry_boss_button.pressed.connect(_on_retry_boss_pressed)
	close_button.pressed.connect(close_modal)


func open_boss_encounter(boss_room: BossChamberRoom, player: PlayerController) -> void:
	_active_room = boss_room
	_active_boss = boss_room
	_player_ref = player
	boss_hp_box.visible = true
	retry_boss_button.visible = false
	feedback_label.text = "Select the right answer to strike the Guardian Boss!"
	_refresh_boss_round_ui()
	visible = true


func _refresh_boss_round_ui() -> void:
	if _active_boss == null or _player_ref == null:
		return
	boss_hp_label.text = "Guardian Boss HP: %d / %d" % [_active_boss.boss_hp, _active_boss.boss_max_hp]
	boss_hp_bar.max_value = float(maxi(1, _active_boss.boss_max_hp))
	boss_hp_bar.value = float(_active_boss.boss_hp)

	player_hp_label.text = "Player HP: %d / %d" % [_player_ref.hp, _player_ref.max_hp]
	player_hp_bar.max_value = float(_player_ref.max_hp)
	player_hp_bar.value = float(_player_ref.hp)

	var round_data := _active_boss.get_active_round()
	_active_question = round_data
	header_label.text = "Guardian's Chamber · Boss Battle (%d HP left)" % _active_boss.boss_hp
	prompt_label.text = str(round_data.get("prompt", "Final Trial"))

	for child in choices_box.get_children():
		child.queue_free()

	choices_box.visible = true
	text_answer_box.visible = false
	if _player_ref.hp <= 0:
		retry_boss_button.visible = true
		feedback_label.text = "You fell to the Guardian Boss! Click Retry Boss Encounter."
		return

	var choices: Array = round_data.get("choices", [])
	for choice in choices:
		var btn := Button.new()
		btn.text = str(choice)
		btn.alignment = HORIZONTAL_ALIGNMENT_LEFT
		btn.pressed.connect(_evaluate_boss_choice.bind(str(choice)))
		choices_box.add_child(btn)


func _evaluate_boss_choice(selected: String) -> void:
	if _active_boss == null:
		return
	var expected := str(_active_question.get("answer", "")).strip_edges().to_lower()
	if selected.strip_edges().to_lower() == expected:
		var defeated := _active_boss.apply_boss_hit()
		var expl := str(_active_question.get("explanation", "Direct hit!"))
		if defeated:
			boss_hp_label.text = "Guardian Boss HP: 0 / %d" % _active_boss.boss_max_hp
			boss_hp_bar.value = 0.0
			for child in choices_box.get_children():
				child.queue_free()
			feedback_label.text = "BOSS DEFEATED! %s — Walk into the Exit Portal to finish the dungeon!" % expl
			trial_passed.emit(_active_boss)
		else:
			feedback_label.text = "Direct Hit! Boss takes damage. %s" % expl
			_refresh_boss_round_ui()
	else:
		_active_boss.trigger_boss_counterattack()
		feedback_label.text = "Wrong answer! Boss counterattacks for -20 HP!"
		_refresh_boss_round_ui()


func _on_retry_boss_pressed() -> void:
	if _active_boss != null:
		AudioManager.play_sfx_global(get_tree(), "ui_click")
		boss_retry_requested.emit(_active_boss)


func open_for_room(room: DungeonRoom) -> void:
	_active_room = room
	_active_boss = null
	boss_hp_box.visible = false
	retry_boss_button.visible = false
	_active_question = room.question_data
	feedback_label.text = ""
	answer_input.text = ""

	var q_type := str(_active_question.get("type", "identification"))
	var topic := str(_active_question.get("topic", "General"))
	header_label.text = "Guardian Trial · %s · %s" % [
		topic, q_type.replace("_", " ").capitalize()
	]
	prompt_label.text = str(_active_question.get("prompt", "No question loaded."))

	for child in choices_box.get_children():
		child.queue_free()

	if q_type == "multiple_choice":
		choices_box.visible = true
		text_answer_box.visible = false
		var choices: Array = _active_question.get("choices", [])
		for choice in choices:
			var btn := Button.new()
			btn.text = str(choice)
			btn.alignment = HORIZONTAL_ALIGNMENT_LEFT
			btn.pressed.connect(_evaluate_multiple_choice.bind(str(choice)))
			choices_box.add_child(btn)
	else:
		choices_box.visible = false
		text_answer_box.visible = true
		answer_input.grab_focus()

	visible = true


func close_modal() -> void:
	AudioManager.play_sfx_global(get_tree(), "ui_click")
	visible = false
	modal_closed.emit()


func _evaluate_multiple_choice(selected: String) -> void:
	var expected := str(_active_question.get("answer", "")).strip_edges().to_lower()
	if selected.strip_edges().to_lower() == expected:
		_handle_correct()
	else:
		AudioManager.play_sfx_global(get_tree(), "wrong")
		feedback_label.text = "Incorrect. Review the concept and try again."


func _on_submit_text_pressed() -> void:
	var user_raw := answer_input.text.strip_edges()
	if user_raw.is_empty():
		feedback_label.text = "Please type an answer before submitting."
		return
	var expected := str(_active_question.get("answer", "")).strip_edges().to_lower()
	if user_raw.to_lower() == expected or expected in user_raw.to_lower():
		_handle_correct()
	else:
		AudioManager.play_sfx_global(get_tree(), "wrong")
		feedback_label.text = "Not quite. Check key terminology from the PDF."


func _handle_correct() -> void:
	AudioManager.play_sfx_global(get_tree(), "correct")
	var explanation := str(_active_question.get("explanation", "Trial passed!"))
	feedback_label.text = "Correct! %s" % explanation
	if _active_room != null:
		_active_room.mark_cleared()
		trial_passed.emit(_active_room)
"""

GD_API_CLIENT = r"""
extends HTTPRequest
class_name ApiClient

## Communicates with the local Python KnowBound HTTP service:
## - GET  /api/questions/latest  (fetch latest generated dungeon JSON)
## - POST /api/process           (multipart PDF upload -> validate -> generate JSON)
## Uses QuestionDataLoader for parsing bundled fallback JSON when offline.

@export var backend_url: String = "http://127.0.0.1:8000/api/questions/latest"
@export var process_url: String = "http://127.0.0.1:8000/api/process"
@export var local_fallback_path: String = "res://data/questions.json"

signal questions_loaded(payload: Dictionary, source: String)
signal upload_failed(error_message: String)

var _pending_mode: String = "fetch"
var _loader := QuestionDataLoader.new()


func _ready() -> void:
	timeout = 12.0
	request_completed.connect(_on_request_completed)


func fetch_latest_questions() -> void:
	_pending_mode = "fetch"
	var err := request(backend_url)
	if err != OK:
		load_local_json()


func upload_pdf_and_generate(pdf_path: String, question_count: int = 5, seed_value: int = 42) -> void:
	if not FileAccess.file_exists(pdf_path):
		upload_failed.emit("Selected PDF file does not exist.")
		return

	var pdf_bytes := FileAccess.get_file_as_bytes(pdf_path)
	if pdf_bytes.is_empty():
		upload_failed.emit("Selected PDF file is empty.")
		return

	var boundary := "----KnowBoundBoundary7429"
	var filename := pdf_path.get_file()
	var body := PackedByteArray()

	body.append_array(("--%s\r\n" % boundary).to_utf8_buffer())
	body.append_array('Content-Disposition: form-data; name="question_count"\r\n\r\n'.to_utf8_buffer())
	body.append_array(("%d\r\n" % question_count).to_utf8_buffer())

	body.append_array(("--%s\r\n" % boundary).to_utf8_buffer())
	body.append_array('Content-Disposition: form-data; name="seed"\r\n\r\n'.to_utf8_buffer())
	body.append_array(("%d\r\n" % seed_value).to_utf8_buffer())

	body.append_array(("--%s\r\n" % boundary).to_utf8_buffer())
	body.append_array(
		('Content-Disposition: form-data; name="file"; filename="%s"\r\nContent-Type: application/pdf\r\n\r\n' % filename).to_utf8_buffer()
	)
	body.append_array(pdf_bytes)
	body.append_array(("\r\n--%s--\r\n" % boundary).to_utf8_buffer())

	var headers := PackedStringArray([
		"Content-Type: multipart/form-data; boundary=%s" % boundary
	])
	_pending_mode = "upload"
	var err := request_raw(process_url, headers, HTTPClient.METHOD_POST, body)
	if err != OK:
		upload_failed.emit("Could not start upload request to %s." % process_url)


func load_local_json() -> void:
	var parsed := _loader.load_json_file(local_fallback_path)
	if not parsed.is_empty():
		questions_loaded.emit(parsed, "local_json")


func _on_request_completed(
	result: int,
	response_code: int,
	_headers: PackedStringArray,
	body: PackedByteArray
) -> void:
	var text := body.get_string_from_utf8()
	var parsed := _loader.load_from_json_string(text)

	if _pending_mode == "upload":
		if result != RESULT_SUCCESS or response_code != 200:
			var err_msg := str(parsed.get("message", ""))
			if err_msg.is_empty():
				err_msg = "Python server unreachable (run 'python3 server.py --serve') or returned HTTP %d." % response_code
			upload_failed.emit(err_msg)
			return
		if parsed.has("questions"):
			questions_loaded.emit(parsed, "pdf_upload")
		else:
			upload_failed.emit("Backend response did not include generated questions.")
		return

	if result != RESULT_SUCCESS or response_code != 200:
		load_local_json()
		return
	if parsed.has("questions"):
		questions_loaded.emit(parsed, "python_http_service")
	else:
		load_local_json()
"""

GD_GAME_MANAGER = r"""
extends Node
class_name GameManager

## Orchestrates Main Menu PDF Upload -> Python JSON generation -> 5-Room Dungeon
## generation, FNF-styled HUD, AudioManager music transitions, and Boss Battle victory.

@onready var api_client: ApiClient = $"../ApiClient"
@onready var question_loader: QuestionDataLoader = $"../QuestionDataLoader"
@onready var dungeon_generator: DungeonGenerator = $"../DungeonGenerator"
@onready var player: PlayerController = $"../Player"
@onready var hud: CanvasLayer = $"../MainHUD"
@onready var quiz_ui: QuizUI = $"../ChallengeModal"
@onready var main_menu: MainMenuUI = $"../MainMenu"
@onready var audio_manager: AudioManager = $"../AudioManager"

@onready var title_label: Label = $"../MainHUD/TopLeftPanel/Margin/VBox/TitleLabel"
@onready var progress_label: Label = $"../MainHUD/TopLeftPanel/Margin/VBox/ProgressLabel"
@onready var progress_bar: ProgressBar = $"../MainHUD/TopLeftPanel/Margin/VBox/ProgressBar"
@onready var hp_label: Label = $"../MainHUD/TopLeftPanel/Margin/VBox/StatsRow/PlayerHPLabel"
@onready var score_label: Label = $"../MainHUD/TopLeftPanel/Margin/VBox/StatsRow/ScoreLabel"
@onready var fetch_button: Button = $"../MainHUD/TopRightPanel/Margin/VBox/FetchButton"
@onready var seed_button: Button = $"../MainHUD/TopRightPanel/Margin/VBox/SeedButton"
@onready var menu_button: Button = $"../MainHUD/TopRightPanel/Margin/VBox/MenuButton"
@onready var mute_button: Button = $"../MainHUD/TopRightPanel/Margin/VBox/MuteButton"
@onready var toast_banner: PanelContainer = $"../MainHUD/ToastBanner"
@onready var toast_label: Label = $"../MainHUD/ToastBanner/ToastLabel"

var current_payload: Dictionary = {}
var current_seed: int = 42
var cleared_count: int = 0
var total_trials: int = 0
var _toast_seq: int = 0
var _force_random_on_next_load: bool = false


func _ready() -> void:
	randomize()
	FnfTheme.apply_to_control(hud)
	if title_label != null:
		title_label.add_theme_font_size_override("font_size", 20)
	if toast_label != null:
		toast_label.add_theme_font_size_override("font_size", 18)

	player.set_input_locked(true)
	hud.visible = false
	main_menu.show_title()
	if audio_manager != null:
		audio_manager.play_music_state("menu")

	main_menu.pdf_upload_requested.connect(_on_pdf_upload_requested)
	main_menu.quick_start_requested.connect(_on_quick_start_requested)

	api_client.questions_loaded.connect(_on_questions_loaded)
	api_client.upload_failed.connect(_on_upload_failed)

	player.interact_requested.connect(_on_player_interact_requested)
	player.hp_changed.connect(_on_player_hp_changed)
	player.score_changed.connect(_on_player_score_changed)
	player.player_defeated.connect(_on_player_defeated)

	quiz_ui.trial_passed.connect(_on_trial_passed)
	quiz_ui.boss_retry_requested.connect(_on_boss_retry_requested)
	quiz_ui.modal_closed.connect(func(): player.set_input_locked(false))

	fetch_button.pressed.connect(func():
		AudioManager.play_sfx_global(get_tree(), "ui_click")
		api_client.fetch_latest_questions()
	)
	seed_button.pressed.connect(_on_regenerate_seed_pressed)
	menu_button.pressed.connect(_on_open_menu_pressed)
	if mute_button != null:
		mute_button.pressed.connect(_on_toggle_mute)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_M:
		_on_toggle_mute()


func _on_toggle_mute() -> void:
	if audio_manager == null:
		return
	var is_muted := audio_manager.toggle_mute()
	if mute_button != null:
		mute_button.text = "Audio: OFF [M]" if is_muted else "Audio: ON [M]"


func _on_pdf_upload_requested(pdf_path: String, question_count: int = 0) -> void:
	var run_seed: int = randi_range(1, 999999)
	current_seed = run_seed
	_force_random_on_next_load = false
	api_client.upload_pdf_and_generate(pdf_path, question_count, run_seed)


func _on_quick_start_requested() -> void:
	current_seed = randi_range(1, 999999)
	_force_random_on_next_load = true
	api_client.load_local_json()


func _on_upload_failed(err_msg: String) -> void:
	main_menu.set_status("Error: %s" % err_msg)


func _on_open_menu_pressed() -> void:
	AudioManager.play_sfx_global(get_tree(), "ui_click")
	player.set_input_locked(true)
	hud.visible = false
	if audio_manager != null:
		audio_manager.play_music_state("menu")
	main_menu.show_upload_step()


func _on_questions_loaded(payload: Dictionary, source: String) -> void:
	current_payload = payload
	if not _force_random_on_next_load:
		current_seed = int(payload.get("seed", current_seed))
	var doc_name := str(payload.get("source_document", {}).get("filename", "Study PDF"))
	title_label.text = "KnowBound · %s (%s)" % [doc_name, source]

	main_menu.hide_menu()
	hud.visible = true
	player.reset_stats()
	_build_dungeon(current_seed, _force_random_on_next_load)
	_force_random_on_next_load = false
	player.set_input_locked(false)
	if audio_manager != null:
		audio_manager.play_music_state("dungeon")
	_show_toast("Dungeon randomly forged with %d rooms (%d questions)! Left Click to strike!" % [
		dungeon_generator.spawned_rooms.size(), total_trials
	])


func _on_regenerate_seed_pressed() -> void:
	AudioManager.play_sfx_global(get_tree(), "ui_click")
	current_seed = randi_range(1, 999999)
	player.reset_stats()
	_build_dungeon(current_seed, true)
	if audio_manager != null:
		audio_manager.play_music_state("dungeon")
	_show_toast("Dungeon randomized with Seed %d (%d rooms)." % [
		current_seed, dungeon_generator.spawned_rooms.size()
	])


func _build_dungeon(seed_to_use: int, force_random_rooms: bool = false) -> void:
	var questions := question_loader.extract_questions(current_payload)
	var stats := dungeon_generator.generate_from_questions(questions, seed_to_use, force_random_rooms)
	cleared_count = 0
	total_trials = maxi(1, questions.size())

	player.global_position = stats["spawn_position"]
	player.velocity = Vector3.ZERO

	for room in dungeon_generator.spawned_rooms:
		room.room_cleared.connect(_on_room_cleared)
		room.status_message.connect(_show_toast)
		room.damage_player_requested.connect(func(amt: int): player.take_damage(amt))
		room.reward_player_requested.connect(_on_reward_player)
		if room.room_kind == "boss_chamber":
			room.exit_portal_entered.connect(_on_dungeon_completed)

	_update_hud()


func _on_player_interact_requested(target: Node) -> void:
	var room := target.get_meta("room_ref", null) as DungeonRoom
	if room == null or room.is_cleared:
		return
	if room is BossChamberRoom:
		player.set_input_locked(true)
		if audio_manager != null:
			audio_manager.play_music_state("boss")
		quiz_ui.open_boss_encounter(room as BossChamberRoom, player)
	else:
		room.handle_player_interaction(target, player)


func _on_boss_retry_requested(boss_room: BossChamberRoom) -> void:
	player.heal(player.max_hp)
	boss_room.assign_question(boss_room.question_data, boss_room.room_index)
	quiz_ui.open_boss_encounter(boss_room, player)


func _on_room_cleared(_room: DungeonRoom) -> void:
	cleared_count += 1
	_update_hud()


func _on_trial_passed(_room: DungeonRoom) -> void:
	_update_hud()


func _on_reward_player(heal_amount: int, score_amount: int) -> void:
	if heal_amount > 0:
		player.heal(heal_amount)
	if score_amount > 0:
		player.add_score(score_amount)


func _on_player_hp_changed(cur_hp: int, max_hp_val: int) -> void:
	hp_label.text = "HP: %d / %d" % [cur_hp, max_hp_val]


func _on_player_score_changed(new_score: int) -> void:
	score_label.text = "Score: %d" % new_score


func _on_player_defeated() -> void:
	if quiz_ui.visible:
		return
	player.heal(player.max_hp)
	_show_toast("HP depleted! Restored to full health to continue the trial.")


func _on_dungeon_completed() -> void:
	AudioManager.play_sfx_global(get_tree(), "victory")
	_show_toast("VICTORY! All %d Trials Cleared · Final Score: %d" % [total_trials, player.score])
	progress_label.text = "Dungeon Completed! %d / %d Rooms · Seed %d" % [
		cleared_count, total_trials, current_seed
	]


func _show_toast(msg: String) -> void:
	_toast_seq += 1
	var my_seq := _toast_seq
	toast_label.text = msg
	toast_banner.visible = true
	await get_tree().create_timer(4.2).timeout
	if my_seq == _toast_seq:
		toast_banner.visible = false


func _update_hud() -> void:
	progress_label.text = "Rooms Cleared: %d / %d · Total Rooms: %d · Seed: %d" % [
		cleared_count,
		total_trials,
		dungeon_generator.spawned_rooms.size(),
		current_seed,
	]
	progress_bar.max_value = float(total_trials)
	progress_bar.value = float(cleared_count)
"""

PROJECT_README_MD = r"""
# KnowBound — Chapter 1 Capstone Project

KnowBound converts validated educational PDFs into AI-generated (or offline-fallback)
question sets stored in SQLite and exported as JSON, then procedurally scales a 3D
third-person roguelike dungeon in **Godot 4.6** with 5 distinct gameplay rooms,
cartoonish Friday Night Funkin' (purple/yellow, bold-outlined) UI styling, animated
character sprites, challenging Room 1 enemy AI, and Pixabay audio support.

## 1. Where to Paste Your AI API Key
1. Open `backend/.env.example`, copy it to `backend/.env`.
2. Replace `YOUR_AI_API_KEY_HERE` with your real Gemini API key:
   ```env
   GEMINI_API_KEY="YOUR_AI_API_KEY_HERE"
   ```
   While the placeholder remains unchanged, `question_generator.py` uses its
   deterministic source-grounded offline fallback so you can test everything immediately.

## 2. Run the Python Backend & Test with a PDF
```bash
cd backend
pip install -r requirements.txt
python3 create_sample_pdf.py

# Start the HTTP service (required for Godot Main Menu "Upload File"):
python3 server.py --serve

# Run automated backend unit tests:
python3 -m unittest test_pipeline.py -v
```

## 3. Open & Play in Godot 4.6
1. Open **Godot 4.6** -> Click **Import** -> Select `godot_project/project.godot`.
2. Open `scenes/Main.tscn` and press **F5**.
3. On the **Main Menu**, click **PLAY (UPLOAD PDF)** -> click **UPLOAD FILE** to open your file explorer, pick a `.pdf` (for example `backend/sample_study_guide.pdf`), and KnowBound generates the 5-room dungeon from that PDF! (Or click **QUICK START** to test with bundled placeholder JSON right away.)
4. **Pixabay Audio**: Built-in FNF-style synth music and sound effects play immediately. To use downloaded Pixabay `.mp3` / `.ogg` / `.wav` tracks, either click **LOAD PIXABAY MUSIC** on the Title Screen or drop files into `godot_project/assets/audio/` (see `godot_project/assets/audio/README_PIXABAY.txt`). Press `[M]` anytime to mute/unmute.
5. **5 Challenge Room Scenes** (each reusable & standalone-testable via `QuestionDataLoader.gd`):
   - `scenes/MonsterArenaRoom.tscn`: **Challenging Room 1 Beast** actively pursues you with telegraphed lunges and shockwave slams (`150 HP`, enrages below `50%`). **Left Click** (or `[F]`) to strike/shoot, `[Shift]` / Right Click to dodge-dash, pick up its Knowledge Orb (`[E]`), and place it in the matching hole (`[E]`).
   - `scenes/TreasureChamberRoom.tscn`: Open the chest matching the correct answer (`[E]`); wrong chests spring a HP trap.
   - `scenes/AncientTrialRoom.tscn`: Step on the rune pressure plates in exact sequence; wrong steps deal damage and reset.
   - `scenes/ArchersTrialRoom.tscn`: Aim crosshair (`+`) and shoot (`[F]` or Left Click) the target matching the correct answer.
   - `scenes/BossChamberRoom.tscn`: Engage the animated Guardian Boss (`[E]`) in multi-round combat until Boss HP hits 0 and the Exit Portal unlocks.
"""


FILES: dict[str, tuple[str, bool]] = {
    "README.md": (PROJECT_README_MD, False),
    "backend/.env.example": (BACKEND_ENV_EXAMPLE, False),
    "backend/requirements.txt": (BACKEND_REQUIREMENTS, False),
    "backend/config.py": (BACKEND_CONFIG_PY, False),
    "backend/db.py": (BACKEND_DB_PY, False),
    "backend/pdf_processor.py": (BACKEND_PDF_PROCESSOR_PY, False),
    "backend/question_generator.py": (BACKEND_QUESTION_GENERATOR_PY, False),
    "backend/validator.py": (BACKEND_VALIDATOR_PY, False),
    "backend/create_sample_pdf.py": (BACKEND_CREATE_SAMPLE_PDF_PY, True),
    "backend/server.py": (BACKEND_SERVER_PY, True),
    "backend/test_pipeline.py": (BACKEND_TESTS_PY, False),
    "godot_project/project.godot": (GODOT_PROJECT_FILE, False),
    "godot_project/icon.svg": (GODOT_ICON_SVG, False),
    "godot_project/assets/audio/README_PIXABAY.txt": (AUDIO_PIXABAY_README, False),
    "godot_project/data/questions.json": (GODOT_SAMPLE_QUESTIONS_JSON, False),
    "godot_project/scenes/ArrowProjectile.tscn": (TSCN_ARROW_PROJECTILE, False),
    "godot_project/scenes/Player.tscn": (TSCN_PLAYER, False),
    "godot_project/scenes/RoomBase.tscn": (TSCN_ROOM_BASE, False),
    "godot_project/scenes/StartRoom.tscn": (TSCN_START_ROOM, False),
    "godot_project/scenes/MonsterArenaRoom.tscn": (TSCN_MONSTER_ARENA_ROOM, False),
    "godot_project/scenes/TreasureChamberRoom.tscn": (TSCN_TREASURE_CHAMBER_ROOM, False),
    "godot_project/scenes/AncientTrialRoom.tscn": (TSCN_ANCIENT_TRIAL_ROOM, False),
    "godot_project/scenes/ArchersTrialRoom.tscn": (TSCN_ARCHERS_TRIAL_ROOM, False),
    "godot_project/scenes/BossChamberRoom.tscn": (TSCN_BOSS_CHAMBER_ROOM, False),
    "godot_project/scenes/MainMenu.tscn": (TSCN_MAIN_MENU, False),
    "godot_project/scenes/MainHUD.tscn": (TSCN_MAIN_HUD, False),
    "godot_project/scenes/ChallengeModal.tscn": (TSCN_CHALLENGE_MODAL, False),
    "godot_project/scenes/Main.tscn": (TSCN_MAIN, False),
    "godot_project/scripts/FnfTheme.gd": (GD_FNF_THEME, False),
    "godot_project/scripts/AnimatedSpriteFactory.gd": (GD_ANIMATED_SPRITE_FACTORY, False),
    "godot_project/scripts/AudioManager.gd": (GD_AUDIO_MANAGER, False),
    "godot_project/scripts/QuestionDataLoader.gd": (GD_QUESTION_DATA_LOADER, False),
    "godot_project/scripts/ArrowProjectile.gd": (GD_ARROW_PROJECTILE, False),
    "godot_project/scripts/PlayerController.gd": (GD_PLAYER_CONTROLLER, False),
    "godot_project/scripts/DungeonRoom.gd": (GD_DUNGEON_ROOM, False),
    "godot_project/scripts/MonsterArenaRoom.gd": (GD_MONSTER_ARENA_ROOM, False),
    "godot_project/scripts/TreasureChamberRoom.gd": (GD_TREASURE_CHAMBER_ROOM, False),
    "godot_project/scripts/AncientTrialRoom.gd": (GD_ANCIENT_TRIAL_ROOM, False),
    "godot_project/scripts/ArchersTrialRoom.gd": (GD_ARCHERS_TRIAL_ROOM, False),
    "godot_project/scripts/BossChamberRoom.gd": (GD_BOSS_CHAMBER_ROOM, False),
    "godot_project/scripts/DungeonGenerator.gd": (GD_DUNGEON_GENERATOR, False),
    "godot_project/scripts/MainMenuUI.gd": (GD_MAIN_MENU_UI, False),
    "godot_project/scripts/QuizUI.gd": (GD_QUIZ_UI, False),
    "godot_project/scripts/ApiClient.gd": (GD_API_CLIENT, False),
    "godot_project/scripts/GameManager.gd": (GD_GAME_MANAGER, False),
}


def scaffold_project(output_dir: Path, force: bool = False) -> list[Path]:
    if output_dir.exists() and any(output_dir.iterdir()) and not force:
        raise FileExistsError(
            f"Target directory '{output_dir}' already exists and is non-empty. "
            "Pass --force to overwrite."
        )

    created: list[Path] = []
    for rel_path, (content, is_exec) in FILES.items():
        created.append(write_file(output_dir, rel_path, content, executable=is_exec))

    # Ensure runtime data/export directories exist for the SQLite DB & JSON output
    (output_dir / "backend" / "data").mkdir(parents=True, exist_ok=True)
    (output_dir / "backend" / "exports").mkdir(parents=True, exist_ok=True)
    return created


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Scaffold the complete KnowBound backend + Godot 4.6 project on disk."
    )
    parser.add_argument(
        "--output",
        type=str,
        default="knowbound",
        help="Destination folder where backend/ and godot_project/ will be created.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing files in the target directory.",
    )
    args = parser.parse_args()

    out_path = Path(args.output).resolve()
    try:
        created = scaffold_project(out_path, force=args.force)
    except FileExistsError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"KnowBound project scaffolded successfully at: {out_path}")
    print(f"Generated {len(created)} files:")
    for item in created:
        print(f"  - {item.relative_to(out_path)}")
    print("\nNext steps:")
    print(f"  1. Copy {out_path / 'backend' / '.env.example'} to .env and paste your GEMINI_API_KEY.")
    print(f"  2. Run: cd {out_path / 'backend'} && python3 create_sample_pdf.py && python3 server.py --pdf sample_study_guide.pdf")
    print(f"  3. Open {out_path / 'godot_project' / 'project.godot'} in Godot 4.6.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
