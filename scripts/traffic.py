"""Generate accepted and rejected requests for a local alert demonstration."""

import argparse
import random
import time

import httpx

VALID_CATEGORIES = ("general", "web", "mobile", "api")
ERROR_CATEGORY = "sports"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://localhost:8080")
    parser.add_argument("--rps", type=float, default=5)
    parser.add_argument("--error-ratio", type=float, default=0)
    parser.add_argument("--duration", type=float, default=60)
    args = parser.parse_args()
    if args.rps <= 0:
        parser.error("--rps must be greater than zero")
    if not 0 <= args.error_ratio <= 1:
        parser.error("--error-ratio must be between zero and one")
    if args.duration <= 0:
        parser.error("--duration must be greater than zero")
    return args


def print_summary(counts: dict[str, int], elapsed: float) -> None:
    print(
        f"{elapsed:.0f}s: sent={counts['sent']} 2xx={counts['2xx']} "
        f"4xx={counts['4xx']} 5xx={counts['5xx']} "
        f"connection_errors={counts['connection_errors']}",
        flush=True,
    )


def main() -> int:
    args = parse_args()
    counts = {key: 0 for key in ("sent", "2xx", "4xx", "5xx", "connection_errors")}
    start = time.monotonic()
    end = start + args.duration
    next_send = start
    next_summary = start + 10

    try:
        with httpx.Client(base_url=args.base_url, timeout=5) as client:
            while time.monotonic() < end:
                delay = min(next_send - time.monotonic(), end - time.monotonic())
                if delay > 0:
                    time.sleep(delay)
                if time.monotonic() >= end:
                    break

                category = (
                    ERROR_CATEGORY
                    if random.random() < args.error_ratio
                    else random.choice(VALID_CATEGORIES)
                )
                counts["sent"] += 1
                try:
                    response = client.post("/requests", json={"category": category})
                    if 200 <= response.status_code < 300:
                        counts["2xx"] += 1
                    elif 400 <= response.status_code < 500:
                        counts["4xx"] += 1
                    elif 500 <= response.status_code < 600:
                        counts["5xx"] += 1
                except httpx.RequestError:
                    counts["connection_errors"] += 1

                next_send += 1 / args.rps
                now = time.monotonic()
                if now >= next_summary:
                    print_summary(counts, now - start)
                    next_summary += 10
    except KeyboardInterrupt:
        print("Interrupted; stopping traffic.", flush=True)
    finally:
        print_summary(counts, time.monotonic() - start)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
