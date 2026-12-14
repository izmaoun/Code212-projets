#!/usr/bin/env python3
"""Same fixed workload for each address; local progressive promotion simulation."""
import argparse
import concurrent.futures
import json
import math
import time
import urllib.request


def observe(url, count, duration, workers, threshold):
    deadline = time.monotonic()

    def request(index):
        time.sleep(max(0, deadline + index * duration / count - time.monotonic()))
        started = time.monotonic()
        try:
            with urllib.request.urlopen(url.rstrip("/") + "/probe", timeout=5) as response:
                response.read()
                return (time.monotonic() - started) * 1000
        except OSError:
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        samples = list(executor.map(request, range(count)))
    latencies = sorted(value for value in samples if value is not None)
    p95 = latencies[math.ceil(.95 * len(latencies)) - 1] if latencies else None
    return dict(url=url, requests=count, successful=len(latencies), seconds=round(time.monotonic()-deadline, 3),
                p95_ms=round(p95, 2) if p95 is not None else None, max_ms=threshold,
                accepted=len(latencies) == count and p95 is not None and p95 <= threshold)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("urls", nargs="+")
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--duration", type=float, default=15)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--threshold", type=float, default=500)
    args = parser.parse_args()
    if min(args.count, args.duration, args.workers, args.threshold) <= 0:
        parser.error("Les paramètres de charge doivent être positifs")
    print(json.dumps([observe(url, args.count, args.duration, args.workers, args.threshold)
                      for url in args.urls], indent=2))


if __name__ == "__main__":
    main()
