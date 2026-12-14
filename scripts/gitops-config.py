#!/usr/bin/env python3
import argparse
import re
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("manifest")
parser.add_argument("repository")
parser.add_argument("digest")
args = parser.parse_args()
if not re.fullmatch(r"[a-z0-9.-]+(?::[0-9]+)?/[a-z0-9._/-]+", args.repository):
    parser.error("Dépôt OCI invalide")
if not re.fullmatch(r"sha256:[a-f0-9]{64}", args.digest):
    parser.error("Digest OCI invalide")
path = Path(args.manifest)
text = path.read_text()
text, repositories = re.subn(r"(?m)^    newName: \S+$", f"    newName: {args.repository}", text)
text, digests = re.subn(r"(?m)^    digest: sha256:[a-f0-9]{64}$", f"    digest: {args.digest}", text)
if repositories != 1 or digests != 1:
    parser.error("Une seule substitution d’image est attendue")
path.write_text(text)
