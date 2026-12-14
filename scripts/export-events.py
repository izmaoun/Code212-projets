#!/usr/bin/env python3
import argparse
import csv
import json
import urllib.request

COLUMNS = ("submission_id", "version", "commit_sha", "commit_at", "event", "build_number", "occurred_at", "image_digest")


def export(base, output, ids=()):
    def fetch(path):
        with urllib.request.urlopen(base.rstrip("/") + "/api/submissions" + path, timeout=10) as response:
            return json.load(response)

    selected = [fetch(f"/{id}") for id in ids] if ids else fetch("")
    with open(output, "w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(COLUMNS)
        for revision in selected:
            for event in fetch(f"/{revision['id']}/history"):
                writer.writerow([revision["id"], revision["version"], revision["commit_sha"], revision["commit_at"],
                                 event["event_type"], event["build_number"], event["occurred_at"], event["image_digest"]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("output")
    parser.add_argument("ids", type=int, nargs="*")
    args = parser.parse_args()
    export(args.base, args.output, args.ids)
