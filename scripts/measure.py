#!/usr/bin/env python3
"""Délai commit-recette et fréquence pour une fenêtre UTC semi-ouverte."""
import argparse
import csv
from datetime import datetime


def calculate(source, start, end):
    if start >= end:
        raise ValueError("Le début doit précéder la fin")
    delivered = {}
    with open(source, newline="") as stream:
        for event in csv.DictReader(stream):
            if event["event"] != "RECIPE_PASSED":
                continue
            time = datetime.fromisoformat(event["occurred_at"])
            key = (event["submission_id"], event["commit_sha"])
            if start <= time < end and (key not in delivered or time < delivered[key][0]):
                delivered[key] = time, event
    print("Version | Soumission | SHA | Build | Délai (min)")
    for time, event in sorted(delivered.values(), key=lambda item: item[0]):
        minutes = (time - datetime.fromisoformat(event["commit_at"])).total_seconds() / 60
        if minutes < 0:
            raise ValueError(f"Recette antérieure au commit : {event['commit_sha']}")
        print(f"{event['version']} | {event['submission_id']} | {event['commit_sha']} | "
              f"{event['build_number']} | {minutes:.2f}")
    days = (end - start).total_seconds() / 86400
    print(f"[{start.isoformat()}, {end.isoformat()}[ : {len(delivered)} livraison(s), "
          f"{len(delivered) / days:.4f} livraison(s)/jour")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv")
    parser.add_argument("--start", required=True, type=datetime.fromisoformat)
    parser.add_argument("--end", required=True, type=datetime.fromisoformat)
    args = parser.parse_args()
    calculate(args.csv, args.start, args.end)
