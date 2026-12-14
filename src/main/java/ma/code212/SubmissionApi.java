package ma.code212;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import static ma.code212.Workflow.State;

@RestController
@RequestMapping("/api")
class SubmissionApi {
    private final SubmissionRepository repo;

    SubmissionApi(SubmissionRepository repo) {
        this.repo = repo;
    }

    record Project(String name, String repositoryUrl) {}
    record Submit(String version, String commitSha, OffsetDateTime commitAt) {}
    record Build(String commit, long buildNumber, Boolean passed) {}
    record Provenance(String commitSha, long buildNumber, String imageDigest, String imageRepository,
                      OffsetDateTime timestamp) {}
    record Approval(String imageDigest, String approver) {}
    record Recipe(String deployedDigest, Boolean healthy, Boolean analysisPassed, String configRevision) {}
    record Label(String decision, String validator) {}

    @PostMapping("/projects")
    @ResponseStatus(HttpStatus.CREATED)
    Map<String, Object> project(@RequestBody Project body) {
        return repo.one("INSERT INTO project(name, repository_url) VALUES (?, ?) RETURNING *",
                required(body.name()), required(body.repositoryUrl()));
    }

    @PostMapping("/projects/{project}/submissions")
    @ResponseStatus(HttpStatus.CREATED)
    @Transactional
    Map<String, Object> submit(@PathVariable long project, @RequestBody Submit body) {
        repo.one("SELECT id FROM project WHERE id = ?", project);
        var result = repo.one("""
                INSERT INTO submission(project_id, version, commit_sha, commit_at, status)
                VALUES (?, ?, ?, ?, 'VERIFYING') RETURNING *
                """, project, required(body.version()), sha(body.commitSha()), required(body.commitAt()));
        repo.event((Long) result.get("id"), "SUBMITTED");
        return result;
    }

    @GetMapping("/submissions")
    List<Map<String, Object>> submissions() {
        return repo.jdbc().queryForList("SELECT * FROM submission ORDER BY id");
    }

    @GetMapping("/submissions/{id}")
    Map<String, Object> submission(@PathVariable long id) {
        return repo.submission(id, false);
    }

    @GetMapping("/submissions/{id}/history")
    List<Map<String, Object>> history(@PathVariable long id) {
        return repo.history(id);
    }

    @PostMapping("/submissions/{id}/build")
    @Transactional
    Map<String, Object> build(@PathVariable long id, @RequestBody Build body) {
        var row = repo.submission(id, true);
        var previous = (Long) row.get("build_number");
        if (body.buildNumber() <= 0) bad("Numéro de build positif requis");
        State next = Workflow.build(state(row), (String) row.get("commit_sha"), sha(body.commit()),
                previous, body.buildNumber(), required(body.passed()));
        if (previous != null) return row;
        repo.jdbc().update("UPDATE submission SET status = ?, build_number = ?, updated_at = clock_timestamp() WHERE id = ?",
                next.name(), body.buildNumber(), id);
        repo.event(id, body.passed() ? "BUILD_PASSED" : "BUILD_FAILED");
        return submission(id);
    }

    @PostMapping("/submissions/{id}/provenance")
    @Transactional
    Map<String, Object> provenance(@PathVariable long id, @RequestBody Provenance body) {
        var row = repo.submission(id, true);
        Workflow.require(state(row) == State.VERIFIED, "La soumission doit être VERIFIED");
        Workflow.require(Objects.equals(row.get("commit_sha"), sha(body.commitSha()))
                && Objects.equals(row.get("build_number"), body.buildNumber()), "Couple SHA/build incompatible");
        String digest = digest(body.imageDigest());
        String repository = required(body.imageRepository());
        var timestamp = required(body.timestamp());
        if (row.get("image_digest") != null) {
            Workflow.require(digest.equals(row.get("image_digest")) && repository.equals(row.get("image_repository"))
                    && Boolean.TRUE.equals(repo.jdbc().queryForObject(
                            "SELECT provenance_at = ? FROM submission WHERE id = ?", Boolean.class, timestamp, id)), "Provenance déjà enregistrée");
            return row;
        }
        repo.jdbc().update("""
                UPDATE submission SET image_digest = ?, image_repository = ?, provenance_at = ?,
                updated_at = clock_timestamp() WHERE id = ?
                """, digest, repository, timestamp, id);
        repo.event(id, "PROVENANCE_RECORDED");
        return submission(id);
    }

    @PostMapping("/submissions/{id}/approval")
    @Transactional
    Map<String, Object> approval(@PathVariable long id, @RequestBody Approval body) {
        var row = repo.submission(id, true);
        var next = Workflow.approve(state(row), (String) row.get("image_digest"), digest(body.imageDigest()));
        repo.jdbc().update("""
                UPDATE submission SET status = ?, approved_digest = ?, approver = ?,
                updated_at = clock_timestamp() WHERE id = ?
                """, next.name(), body.imageDigest(), required(body.approver()), id);
        repo.event(id, "APPROVED");
        return submission(id);
    }

    @PostMapping("/submissions/{id}/recipe")
    @Transactional
    Map<String, Object> recipe(@PathVariable long id, @RequestBody Recipe body) {
        var row = repo.submission(id, true);
        String running = body.deployedDigest() == null ? null : digest(body.deployedDigest());
        boolean healthy = required(body.healthy());
        boolean passed = required(body.analysisPassed());
        var next = Workflow.recipe(state(row), (String) row.get("approved_digest"), running, healthy, passed);
        String revision = body.configRevision() == null ? null : sha(body.configRevision());
        if (next == State.READY) required(revision);
        repo.jdbc().update("""
                UPDATE submission SET status = ?, deployed_digest = ?, healthy = ?, analysis_passed = ?,
                config_revision = ?, updated_at = clock_timestamp() WHERE id = ?
                """, next.name(), running, healthy, passed, revision, id);
        repo.event(id, next == State.READY ? "RECIPE_PASSED" : "RECIPE_FAILED");
        return submission(id);
    }

    @GetMapping("/submissions/{id}/label")
    Map<String, Object> label(@PathVariable long id) {
        return repo.one("SELECT * FROM product_label WHERE submission_id = ?", id);
    }

    @PostMapping("/submissions/{id}/label")
    @ResponseStatus(HttpStatus.CREATED)
    @Transactional
    Map<String, Object> label(@PathVariable long id, @RequestBody Label body) {
        var row = repo.submission(id, true);
        Workflow.label(state(row));
        var result = repo.one("""
                INSERT INTO product_label(submission_id, commit_sha, image_digest, decision, validator)
                VALUES (?, ?, ?, ?, ?) RETURNING *
                """, id, row.get("commit_sha"), row.get("approved_digest"),
                required(body.decision()), required(body.validator()));
        repo.event(id, "LABEL_RECORDED");
        return result;
    }

    private static State state(Map<String, Object> row) {
        return State.valueOf((String) row.get("status"));
    }

    private static <T> T required(T value) {
        if (value == null || value instanceof String string && string.isBlank()) bad("Champ obligatoire absent");
        return value;
    }

    private static String sha(String value) {
        if (!required(value).matches("[0-9a-f]{40}")) bad("SHA Git complet attendu");
        return value;
    }

    private static String digest(String value) {
        if (!required(value).matches("sha256:[0-9a-f]{64}")) bad("Digest OCI SHA-256 attendu");
        return value;
    }

    private static void bad(String reason) {
        throw new ResponseStatusException(HttpStatus.BAD_REQUEST, reason);
    }

    @ExceptionHandler(DataIntegrityViolationException.class)
    ProblemDetail conflict() {
        return ProblemDetail.forStatusAndDetail(HttpStatus.CONFLICT, "Contrainte d’intégrité violée");
    }
}
