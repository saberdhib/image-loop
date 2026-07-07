"""Indexing CLI — thin client over the backend API.

Usage:
    python -m ingestion.run /path/to/video.mp4 [--title "My clip"] [--wait]
    python -m ingestion.run ./samples/*.mp4 --wait

Keeps ingestion decoupled from the backend internals: it just calls
POST /videos/ingest and (optionally) polls GET /videos/{id}/status.
"""
from __future__ import annotations

import argparse
import sys
import time

import httpx

DEFAULT_API = "http://localhost:8000"


def ingest_one(client: httpx.Client, path: str, title: str | None) -> str | None:
    resp = client.post("/videos/ingest", json={"path": path, "title": title})
    if resp.status_code >= 400:
        print(f"  ! {path}: {resp.status_code} {resp.text[:200]}", file=sys.stderr)
        return None
    data = resp.json()
    flag = " (already indexed)" if data.get("already_indexed") else ""
    print(f"  → {path}: video_id={data['video_id']} status={data['status']}{flag}")
    return data["video_id"]


def wait_for(client: httpx.Client, video_id: str, timeout_s: float = 900) -> None:
    deadline = time.time() + timeout_s
    last = ""
    while time.time() < deadline:
        resp = client.get(f"/videos/{video_id}/status")
        resp.raise_for_status()
        s = resp.json()
        job = s.get("job") or {}
        line = f"    {s['status']} — {job.get('message', '')} ({int((job.get('progress', 0)) * 100)}%)"
        if line != last:
            print(line)
            last = line
        if s["status"] in ("indexed", "failed"):
            if s["status"] == "failed":
                print(f"    ERROR: {s.get('error')}", file=sys.stderr)
            return
        time.sleep(2)
    print("    timed out waiting for indexing", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(description="Index videos into the search engine")
    parser.add_argument("paths", nargs="+", help="video file path(s) on the server")
    parser.add_argument("--title", default=None, help="title (single-file only)")
    parser.add_argument("--api", default=DEFAULT_API, help="backend base URL")
    parser.add_argument("--wait", action="store_true", help="poll until indexing finishes")
    args = parser.parse_args()

    with httpx.Client(base_url=args.api, timeout=120) as client:
        video_ids: list[str] = []
        for path in args.paths:
            title = args.title if len(args.paths) == 1 else None
            vid = ingest_one(client, path, title)
            if vid:
                video_ids.append(vid)
        if args.wait:
            for vid in video_ids:
                wait_for(client, vid)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
