#!/usr/bin/env python3
"""قياس NFR-04 (زمن الاستجابة) لبروتوتايب P09.

- يرسل 20 طلباً متتالياً إلى /api/chat (افتراضي).
- يحسب المتوسط والوسيط وأعلى زمن.
- يحفظ النتائج في ملف JSON.
- الرقم الهدف (target) يُقرأ من معامل --target أو متغير البيئة NFR04_TARGET_MS.
  (لا يتم اختراع قيمة هدف داخل السكربت.)

مثال:
  python3 measure_nfr04.py --base-url http://127.0.0.1:8000 --target 5000 --out nfr04_results.json
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import time
import urllib.error
import urllib.request
from datetime import datetime


def post_json(url: str, payload: dict, timeout: float) -> tuple[int, dict | str]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            try:
                return resp.status, json.loads(body)
            except Exception:
                return resp.status, body
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, json.loads(body)
        except Exception:
            return e.code, body


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure NFR-04 response times for P09 /api/chat")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="Base URL (default: http://127.0.0.1:8000)")
    parser.add_argument("--endpoint", default="/api/chat", help="Endpoint path (default: /api/chat)")
    parser.add_argument("--count", type=int, default=20, help="Number of sequential requests (default: 20)")
    parser.add_argument("--user-id", type=int, default=1, help="user_id for chat payload (default: 1)")
    parser.add_argument("--timeout", type=float, default=30.0, help="HTTP timeout seconds per request")
    parser.add_argument("--target", type=float, default=None, help="Target response time in ms (or set NFR04_TARGET_MS)")
    parser.add_argument("--out", default="nfr04_results.json", help="Output JSON file")
    parser.add_argument("--message", default="هل يوجد نقص في المخزون؟", help="Message to send")
    args = parser.parse_args()

    target = args.target
    if target is None and os.getenv("NFR04_TARGET_MS"):
        try:
            target = float(os.getenv("NFR04_TARGET_MS"))
        except ValueError:
            target = None

    url = args.base_url.rstrip("/") + args.endpoint
    results = []
    durations = []

    print(f"Sending {args.count} sequential requests to {url}")
    if target is None:
        print("Target (NFR-04): غير محدد (مرّر --target أو اضبط NFR04_TARGET_MS). لن يتم اختراع قيمة.")
    else:
        print(f"Target (NFR-04): {target} ms")

    for i in range(1, args.count + 1):
        payload = {"message": args.message, "user_id": args.user_id}
        t0 = time.perf_counter()
        status, body = post_json(url, payload, timeout=args.timeout)
        dt_ms = (time.perf_counter() - t0) * 1000
        durations.append(dt_ms)
        ok = 200 <= status < 300
        mode = body.get("mode") if isinstance(body, dict) else None
        err = body.get("error") if isinstance(body, dict) else None
        results.append({
            "i": i,
            "status_code": status,
            "ok": ok,
            "duration_ms": round(dt_ms, 2),
            "mode": mode,
            "error": err,
        })
        print(f"[{i:02d}/{args.count}] status={status} duration_ms={dt_ms:.2f} mode={mode} error={err}")

    summary = {
        "count": len(durations),
        "avg_ms": round(statistics.mean(durations), 2) if durations else None,
        "median_ms": round(statistics.median(durations), 2) if durations else None,
        "max_ms": round(max(durations), 2) if durations else None,
        "min_ms": round(min(durations), 2) if durations else None,
        "target_ms": target,
        "meets_target": (max(durations) <= target) if (target is not None and durations) else None,
    }

    out = {
        "measured_at": datetime.now().isoformat(timespec="seconds"),
        "url": url,
        "request_payload": {"message": args.message, "user_id": args.user_id},
        "target_ms": target,
        "target_source": "--target/ENV NFR04_TARGET_MS" if target is not None else "NOT_PROVIDED",
        "summary": summary,
        "requests": results,
        "note": "الهدف (target_ms) يجب تحديده من متطلبات المشروع/المشرف. السكربت لا يختلق قيمة هدف.",
    }

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print("\n=== SUMMARY ===")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Saved: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
