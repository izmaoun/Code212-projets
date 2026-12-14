#!/usr/bin/env python3
"""Collect genuine console logs, test reports and metadata from Jenkins builds."""
import argparse
import json
import urllib.error
import urllib.request
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("job", help="URL du job Jenkins")
parser.add_argument("directory", type=Path)
parser.add_argument("build", type=int, nargs="+")
args = parser.parse_args()
args.directory.mkdir(parents=True, exist_ok=True)
for number in args.build:
    base = f"{args.job.rstrip('/')}/{number}/"
    for url, suffix in (("api/json?tree=number,result,building,duration,timestamp,url,actions[parameters[name,value]]", "build.json"),
                        ("consoleText", "console.log"), ("testReport/api/json", "tests.json"),
                        ("artifact/maven.log", "maven.log")):
        try:
            with urllib.request.urlopen(base + url, timeout=25) as source:
                data = source.read()
            if suffix == "build.json" and json.loads(data)["building"]:
                raise SystemExit(f"Build {number} en cours")
            (args.directory / f"jenkins-{number}-{suffix}").write_bytes(data)
        except urllib.error.HTTPError as error:
            if suffix != "tests.json" or error.code != 404:
                raise
