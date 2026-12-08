"""submit: wrap a candidate in a typed promotion-record and land it in queue/."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

from review_queue import diff as diff_mod
from review_queue import frontmatter, schema
from review_queue.records import Record


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _next_id(queue_dir: Path, decided_dir: Path, today: str) -> str:
    """Allocate the next sequential id for `today`."""
    prefix = f"rec-{today}-"
    existing = []
    for directory in (queue_dir, decided_dir):
        for p in directory.glob(f"{prefix}*.md"):
            tail = p.stem.removeprefix(prefix)
            try:
                existing.append(int(tail))
            except ValueError:
                continue
    n = (max(existing) + 1) if existing else 1
    return f"{prefix}{n:03d}"


def submit(
    *,
    candidate_path: Path,
    provenance_ref: str,
    target: str,
    record_type: str,
    queue_dir: Path,
    decided_dir: Path | None = None,
    target_path_for_diff: Path | None = None,
    record_id: str | None = None,
    now: str | None = None,
) -> Record:
    if not provenance_ref or not provenance_ref.strip():
        raise ValueError(
            "provenance_ref is required and must be non-empty. ReviewQueue refuses to enqueue a record without provenance."
        )
    if not candidate_path.exists():
        raise FileNotFoundError(f"candidate not found: {candidate_path}")
    # diff reads the candidate as a file; a directory would raise IsADirectoryError
    # (PermissionError on Windows) deep inside difflib, so reject it up front.
    if not candidate_path.is_file():
        raise FileNotFoundError(f"candidate is not a file: {candidate_path}")
    if target_path_for_diff is not None and target_path_for_diff.exists() and not target_path_for_diff.is_file():
        raise FileNotFoundError(
            f"target-path-for-diff is not a file: {target_path_for_diff}"
        )

    now_iso = now or _now_iso()
    today = now_iso[:10]
    decided_dir = decided_dir or queue_dir.parent / "decided"

    # The review diff and digest must describe the same single read of the payload.
    candidate_bytes = candidate_path.read_bytes()
    candidate_text = diff_mod.review_text(candidate_bytes)
    before = (target_path_for_diff.read_text(encoding="utf-8")
              if target_path_for_diff is not None and target_path_for_diff.exists() else "")

    def review_path(path: Path) -> str:
        resolved = path.resolve()
        repo = queue_dir.parent.resolve()
        return (resolved.relative_to(repo) if resolved.is_relative_to(repo) else path).as_posix()

    candidate_ref = review_path(candidate_path)
    diff_text = diff_mod.unified_text_diff(
        before, candidate_text,
        before_label=review_path(target_path_for_diff) if target_path_for_diff else "/dev/null",
        after_label=candidate_ref,
    )

    fm = {
        "record_type": record_type,
        "candidate_ref": candidate_ref,
        "candidate_sha256": hashlib.sha256(candidate_bytes).hexdigest(),
        "provenance_ref": provenance_ref,
        "diff": diff_text,
        "status": "pending",
        "target": target,
        "created_at": now_iso,
        "verdicts": [],
    }
    body = (
        "# Candidate diff\n\n"
        "```diff\n"
        f"{diff_text}\n"
        "```\n"
    )
    queue_dir.mkdir(parents=True, exist_ok=True)
    while True:
        rid = record_id or _next_id(queue_dir, decided_dir, today)
        fm["id"] = rid
        schema.validate(fm)
        record_path = queue_dir / f"{rid}.md"
        try:
            with record_path.open("x", encoding="utf-8") as handle:
                # A concurrent publisher writes the archive before freeing the queue name.
                archived = (decided_dir / record_path.name).exists()
                if not archived:
                    handle.write(frontmatter.wrap(fm, body))
            if not archived:
                return Record(fm=fm, body=body, path=record_path)
            record_path.unlink()
        except FileExistsError:
            pass
        if record_id is not None:
            raise ValueError(f"record ID already exists: {record_id}")
