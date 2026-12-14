#!/usr/bin/env python3
"""Compare un dépôt Maven vide et le même dépôt réutilisé, par paires."""
import argparse
import csv
from functools import lru_cache, partial
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import subprocess
import tempfile
from threading import Thread
import urllib.request
import time
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("checkout", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("--pairs", type=int, default=2)
parser.add_argument("--mirror-cache", type=Path,
                    help="Miroir HTTP sur boucle locale, limité aux dépendances issues de Maven Central")
args = parser.parse_args()
if args.pairs < 1:
    parser.error("Une paire au minimum est requise")
checkout = args.checkout.resolve()
maven = Path(__file__).resolve().with_name("mvn-java17")
sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip()
args.output.mkdir(parents=True, exist_ok=True)
@lru_cache
def came_from_central(artifact):
    marker = artifact.parent / "_remote.repositories"
    if not marker.is_file():
        return False
    sources = marker.read_text().splitlines()
    if f"{artifact.name}>central=" in sources:
        return True
    if f"{artifact.with_suffix('.pom').name}>central=" not in sources or not artifact.is_file():
        return False
    # Surefire can cache artifacts without recording the repository for the JAR.
    relative = artifact.relative_to(args.mirror_cache.resolve())
    try:
        with urllib.request.urlopen(f"https://repo.maven.apache.org/maven2/{relative}.sha1", timeout=8) as response:
            expected = response.read().decode().strip().split()[0]
    except (OSError, ValueError, IndexError):
        return False
    return hashlib.sha1(artifact.read_bytes()).hexdigest() == expected


class CentralOnly(SimpleHTTPRequestHandler):
    def send_head(self):
        artifact = Path(self.translate_path(self.path)).resolve()
        original = artifact.with_name(artifact.name.removesuffix(".sha1").removesuffix(".md5"))
        if (not artifact.is_relative_to(args.mirror_cache.resolve())
                or original.suffix not in (".jar", ".pom") or not came_from_central(original)):
            self.send_error(404)
            return None
        return super().send_head()

    def log_message(self, *args):
        pass


def run_pairs(settings):
    with (args.output / "benchmark.csv").open("w", newline="") as stream:
        output = csv.writer(stream)
        output.writerow(["pair", "cache", "elapsed_seconds", "exit_code", "commit_sha", "command", "upstream"])
        for pair in range(1, args.pairs + 1):
            with tempfile.TemporaryDirectory(prefix="code212-maven-cache-") as cache:
                for mode in ("empty", "reused"):
                    file = args.output / f"benchmark-{pair}-{mode}.log"
                    with file.open("w") as log:
                        started = time.monotonic()
                        result = subprocess.run([maven, *settings, f"-Dmaven.repo.local={cache}", "clean", "test"],
                                                cwd=checkout, stdout=log, stderr=subprocess.STDOUT)
                        upstream = "central-local-mirror" if settings else "maven-central"
                        output.writerow([pair, mode, round(time.monotonic() - started, 2), result.returncode,
                                         sha, "mvn clean test", upstream])
                        stream.flush()
                    result.check_returncode()


if args.mirror_cache:
    handler = partial(CentralOnly, directory=str(args.mirror_cache.resolve()))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as mirror, tempfile.TemporaryDirectory() as temp:
        config = Path(temp) / "settings.xml"
        config.write_text(f"""<settings><mirrors><mirror><id>central-lab</id><mirrorOf>central</mirrorOf>
            <url>http://127.0.0.1:{mirror.server_port}/</url></mirror></mirrors></settings>""")
        Thread(target=mirror.serve_forever, daemon=True).start()
        try:
            run_pairs(["--settings", str(config)])
        finally:
            mirror.shutdown()
else:
    run_pairs([])
