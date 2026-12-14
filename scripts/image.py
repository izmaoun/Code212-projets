#!/usr/bin/env python3
"""Publish the tested JAR and verify a manifest produced by a trusted CI job."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ACCEPT = ", ".join([
    "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.docker.distribution.manifest.v2+json",
])


def manifest(repository, reference):
    host, name = repository.split("/", 1)
    scheme = os.getenv("REGISTRY_SCHEME", "https")
    headers = {"Accept": ACCEPT}
    if os.getenv("REGISTRY_AUTHORIZATION"):
        headers["Authorization"] = os.environ["REGISTRY_AUTHORIZATION"]
    request = urllib.request.Request(f"{scheme}://{host}/v2/{name}/manifests/{reference}", headers=headers)
    with urllib.request.urlopen(request, timeout=15) as response:
        actual = "sha256:" + hashlib.sha256(response.read()).hexdigest()
        if actual != response.headers.get("Docker-Content-Digest"):
            raise ValueError("Les octets du manifeste diffèrent du digest annoncé par le registre")
    return actual


def verify(path, repository, commit, build, digest):
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError("Digest SHA-256 invalide")
    claim = json.loads(Path(path).read_text())
    keys = ("commitSha", "buildNumber", "imageDigest", "imageRepository")
    if tuple(claim[key] for key in keys) != (commit, build, digest, repository):
        raise ValueError("Provenance incompatible avec le SHA, le build, le dépôt ou le digest présenté")
    if manifest(repository, digest) != digest:
        raise ValueError("Le manifeste immuable ne correspond pas au digest")
    print(f"Provenance acceptée : {commit} build {build} {repository}@{digest}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("publish", "verify"))
    parser.add_argument("repository")
    parser.add_argument("commit")
    parser.add_argument("build", type=int)
    parser.add_argument("path")
    parser.add_argument("--digest")
    args = parser.parse_args()
    try:
        if not re.fullmatch(r"[0-9a-f]{40}", args.commit) or args.build <= 0:
            raise ValueError("SHA Git complet et build positif requis")
        if args.mode == "publish":
            head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
            if head != args.commit or subprocess.check_output(["git", "status", "--porcelain", "-uno"]).strip():
                raise ValueError("Le checkout suivi doit être propre et correspondre au SHA demandé")
            tagged = f"{args.repository}:{head}"
            subprocess.run(["docker", "build", "--provenance=false", "--build-arg", f"COMMIT_SHA={head}", "-t", tagged, "."], check=True)
            subprocess.run(["docker", "push", tagged], check=True)
            digest = manifest(args.repository, head)
            claim = dict(commitSha=head, buildNumber=args.build, imageDigest=digest,
                         imageRepository=args.repository, timestamp=datetime.now(timezone.utc).isoformat())
            Path(args.path).write_text(json.dumps(claim, indent=2) + "\n")
            verify(args.path, args.repository, head, args.build, digest)
        else:
            verify(args.path, args.repository, args.commit, args.build, args.digest or "")
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Provenance refusée : {error}\n")


if __name__ == "__main__":
    main()
