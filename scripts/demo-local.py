#!/usr/bin/env python3
"""Reproduce the three revisions with real PostgreSQL, Docker and the OCI registry."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATABASE_NETWORK = "code212-projets_default"
REPOSITORY = "localhost:5500/code212-projets"
API = "http://127.0.0.1:18080"
STABLE = "http://127.0.0.1:18081"
CANDIDATE = "http://127.0.0.1:18083"
GIT = ["git", "-c", "user.name=Code 212 Démo", "-c", "user.email=demo@code212.invalid"]


def run(args, **kwargs):
    return subprocess.run(args, check=True, text=True, **kwargs)


def read(args, **kwargs):
    return run(args, stdout=subprocess.PIPE, **kwargs).stdout.strip()


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def api(path, value=None, *, status=200, base=API):
    data = None if value is None else json.dumps(value).encode()
    req = urllib.request.Request(base + path, data, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            if response.status != status:
                raise RuntimeError(f"{path} : HTTP {response.status}, attendu {status}")
            return json.load(response)
    except urllib.error.HTTPError as error:
        if status != error.code:
            raise
        return {"httpStatus": error.code, "path": path, "details": error.read().decode()}


def container(name, port, image):
    subprocess.run(["docker", "rm", "-f", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    run(["docker", "run", "-d", "--name", name, "--network", DATABASE_NETWORK,
         "-p", f"127.0.0.1:{port}:8080", "-e", "DB_PASSWORD", "-e", "DB_USER=code212",
         "-e", "DB_URL=jdbc:postgresql://postgres:5432/code212", image])
    base = f"http://127.0.0.1:{port}"
    for attempt in range(90):
        try:
            health = api("/health", base=base)
            if health["status"] == "UP":
                return health
        except OSError:
            pass
        time.sleep(1)
    run(["docker", "logs", name])
    raise RuntimeError(f"Service indisponible : {name}")


def inspect(name, repository_digest):
    declared = read(["docker", "inspect", "--format", "{{.Config.Image}}", name])
    running = read(["docker", "inspect", "--format", "{{.Image}}", name])
    payload = json.loads(read(["docker", "image", "inspect", repository_digest]))[0]
    assert declared == repository_digest and running == payload["Id"] and declared in payload["RepoDigests"]
    return dict(reference=declared, imageId=running, repoDigests=payload["RepoDigests"],
                commitSha=payload["Config"]["Labels"]["org.opencontainers.image.revision"])


def config_commit(gitops, digest, description):
    manifest = gitops / "gitops/manifests/kustomization.yaml"
    run([sys.executable, ROOT / "scripts/gitops-config.py", manifest, REPOSITORY, digest])
    run(GIT + ["add", str(manifest)], cwd=gitops)
    run(GIT + ["commit", "-qm", description], cwd=gitops)
    return read(["git", "rev-parse", "HEAD"], cwd=gitops)


def main(output, existing, logs):
    dirs = {i: output / "evidence" / f"chantier-{i:02}" for i in range(1, 7)}
    for path in dirs.values():
        path.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="code212-demo-") as tmp:
        workspace = Path(tmp)
        builds = {}
        for version, build, passed in (("v1", 1, False), ("v2", 2, True), ("pact", 4, False), ("v3", 3, True)):
            branch = "demo/pact-incompatible" if version == "pact" else f"demo/{version}"
            work = existing / version if existing else workspace / version
            if not existing:
                run(["git", "clone", "-qb", branch, ROOT, work])
            commit, date = read(["git", "show", "-s", "--format=%H %cI"], cwd=work).split()
            assert commit == read(["git", "rev-parse", branch], cwd=ROOT)
            directory = dirs[2 if version == "pact" else 1]
            log = directory / f"local-{version}-maven.log"
            if existing:
                shutil.copyfile(logs / f"code212-{version}.log", log)
                result = "[INFO] BUILD SUCCESS" in log.read_text(errors="replace")
            else:
                with log.open("w") as stream:
                    result = subprocess.run([ROOT / "scripts/mvn-java17", "clean", "verify"], cwd=work,
                                            stdout=stream, stderr=subprocess.STDOUT).returncode == 0
            assert result == passed, f"Résultat inattendu pour {version} : {log}"
            if version in ("v1", "pact"):
                needle = 'syntax error at or near "TABL"' if version == "v1" else "missing the following keys: commit"
                assert needle in log.read_text(errors="replace"), f"Échec inattendu pour {version}"
            for directory_name in ("surefire-reports", "failsafe-reports"):
                for report in (work / "target" / directory_name).glob("TEST-*.xml"):
                    shutil.copyfile(report, directory / f"local-{version}-{report.name}")
            if version == "v2":
                pact = work / "target/pacts/code212-jenkins-result.json"
                shutil.copyfile(pact, dirs[2] / pact.name)
            builds[version] = dict(work=work, sha=commit, date=date, build=build, passed=result)

        stable = builds["v2"]
        with (dirs[3] / "publish-v2.log").open("w") as stream:
            provenance(dirs[3], "v2", stable, stream)
        stable_ref = f"{REPOSITORY}@{stable['digest']}"
        container("code212-demo-api", 18080, stable_ref)
        project = api("/api/projects", {"name": "Code 212 Projets", "repositoryUrl": "git:code212-projets"}, status=201)
        summary = {}
        for version in ("v1", "v2", "v3"):
            candidate = builds[version]
            submission = api(f"/api/projects/{project['id']}/submissions",
                             dict(version=version.upper(), commitSha=candidate["sha"], commitAt=candidate["date"]),
                             status=201)
            assert submission["status"] == "VERIFYING"
            candidate["root"] = f"/api/submissions/{submission['id']}"
            candidate["id"] = submission["id"]
            row = api(candidate["root"] + "/build",
                      dict(commit=candidate["sha"], buildNumber=candidate["build"], passed=candidate["passed"]))
            assert row["status"] == ("VERIFIED" if candidate["passed"] else "TO_FIX")
            summary[version] = {"submitted": submission, "built": row}

        end = builds["v3"]
        with (dirs[3] / "publish-v3.log").open("w") as stream:
            provenance(dirs[3], "v3", end, stream)
        with (dirs[3] / "wrong-digest.log").open("w") as stream:
            result = subprocess.run([sys.executable, ROOT / "scripts/image.py", "verify", REPOSITORY,
                                     stable["sha"], str(stable["build"]), stable["claim"],
                                     "--digest", end["digest"]], stdout=stream, stderr=subprocess.STDOUT)
            assert result.returncode == 1 and result.args[-1] != stable["digest"]
        api(stable["root"] + "/provenance", json.loads(stable["claim"].read_text()))
        write(dirs[3] / "wrong-digest-api.json", approve(stable, end["digest"], status=409))
        write(dirs[3] / "v1-blocked.json", {
            "approval": api(builds["v1"]["root"] + "/approval",
                            dict(imageDigest=stable["digest"], approver="Démo locale"), status=409),
            "label": label(builds["v1"], 409),
        })

        gitops = workspace / "config"
        run(GIT + ["init", "-qb", "recette", gitops])
        shutil.copytree(ROOT / "gitops/manifests", gitops / "gitops/manifests")
        run(GIT + ["add", "."], cwd=gitops)
        run(GIT + ["commit", "-qm", "Socle GitOps"], cwd=gitops)
        summary["v2"]["approved"] = approve(stable, stable["digest"])
        stable_revision = config_commit(gitops, stable["digest"], "Recette V2")
        stable_health = container("code212-demo-stable", 18081, stable_ref)
        stable_running = inspect("code212-demo-stable", stable_ref)
        assert stable_running["commitSha"] == stable["sha"]

        summary["v3"]["approved"] = approve(end, end["digest"])
        candidate_revision = config_commit(gitops, end["digest"], "Recette V3")
        candidate_ref = f"{REPOSITORY}@{end['digest']}"
        candidate_health = container("code212-demo-candidate", 18083, candidate_ref)
        candidate_running = inspect("code212-demo-candidate", candidate_ref)
        assert candidate_running["commitSha"] == end["sha"]

        with (dirs[5] / "load.json").open("w") as stream:
            run([sys.executable, ROOT / "scripts/load.py", STABLE, CANDIDATE], stdout=stream)
        stable_result, candidate_result = json.loads((dirs[5] / "load.json").read_text())
        assert stable_result["accepted"] and not candidate_result["accepted"]
        for version, result, running, health, revision in (
                ("v2", stable_result, stable_running, stable_health, stable_revision),
                ("v3", candidate_result, candidate_running, candidate_health, candidate_revision)):
            build = builds[version]
            summary[version]["final"] = api(build["root"] + "/recipe",
                dict(deployedDigest=running["reference"].split("@")[1], healthy=health["status"] == "UP",
                     analysisPassed=result["accepted"], configRevision=revision))
        assert summary["v2"]["final"]["status"] == "READY"
        assert summary["v3"]["final"]["status"] == "DEPLOY_FAILED"
        summary["v2"]["label"] = label(stable, 201)
        assert summary["v2"]["label"]["image_digest"] == stable["digest"]
        assert summary["v2"]["label"]["commit_sha"] == stable["sha"]
        summary["v3"]["labelRefused"] = label(end, 409)
        summary["v1"]["final"] = api(builds["v1"]["root"])

        rollback = config_commit(gitops, stable["digest"], "Restaure V2")
        restored_health = container("code212-demo-candidate", 18083, stable_ref)
        restored = inspect("code212-demo-candidate", stable_ref)
        write(dirs[4] / "local-recette.json", {
            "v2": dict(revision=stable_revision, health=stable_health, running=stable_running),
            "v3": dict(revision=candidate_revision, health=candidate_health, running=candidate_running),
            "rollback": dict(revision=rollback, health=restored_health, running=restored),
            "stableAfter": api("/health", base=STABLE),
        })
        for name, start, finish in (("candidate", stable_revision, candidate_revision),
                                     ("rollback", candidate_revision, rollback)):
            (dirs[4] / f"{name}.diff").write_text(read(["git", "diff", start, finish], cwd=gitops) + "\n")
        run(["git", "bundle", "create", dirs[4] / "recette.bundle", "recette"], cwd=gitops)
        write(output / "evidence/workflow.json", summary)
        run([sys.executable, ROOT / "scripts/export-events.py", API, output / "data/actual-events.csv",
             *(str(builds[version]["id"]) for version in ("v1", "v2", "v3"))])


def provenance(destination, name, build, stream):
    file = destination / f"provenance-{name}.json"
    run([sys.executable, ROOT / "scripts/image.py", "publish", REPOSITORY, build["sha"],
         str(build["build"]), file], cwd=build["work"], stdout=stream, stderr=subprocess.STDOUT)
    claim = json.loads(file.read_text())
    build["claim"], build["digest"] = file, claim["imageDigest"]
    shutil.copyfile(build["work"] / "target/classes/META-INF/sbom/application.cdx.json",
                    destination / f"sbom-{name}.cdx.json")


def approve(build, digest, status=200):
    if status == 200:
        api(build["root"] + "/provenance", json.loads(build["claim"].read_text()))
    return api(build["root"] + "/approval", dict(imageDigest=digest, approver="Démonstration locale"), status=status)


def label(build, status):
    return api(build["root"] + "/label", dict(decision="ACCEPTE", validator="Démonstration locale"), status=status)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT)
    parser.add_argument("--existing-revisions", type=Path)
    parser.add_argument("--logs", type=Path)
    args = parser.parse_args()
    if bool(args.existing_revisions) != bool(args.logs):
        parser.error("--existing-revisions et --logs doivent être fournis ensemble")
    if not os.getenv("DB_PASSWORD"):
        parser.error("Exporter DB_PASSWORD avant la démonstration")
    os.environ["REGISTRY_SCHEME"] = "http"
    main(args.output.resolve(), args.existing_revisions, args.logs)
