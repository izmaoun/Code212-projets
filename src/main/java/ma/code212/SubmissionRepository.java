package ma.code212;

import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.web.server.ResponseStatusException;

@Repository
class SubmissionRepository {
    private final JdbcTemplate jdbc;

    SubmissionRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    JdbcTemplate jdbc() {
        return jdbc;
    }

    Map<String, Object> one(String query, Object... parameters) {
        return jdbc.queryForList(query, parameters).stream().findFirst()
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Ressource introuvable"));
    }

    Map<String, Object> submission(long id, boolean lock) {
        return one("SELECT * FROM submission WHERE id = ?" + (lock ? " FOR UPDATE" : ""), id);
    }

    List<Map<String, Object>> history(long id) {
        submission(id, false);
        return jdbc.queryForList("SELECT * FROM revision_event WHERE submission_id = ? ORDER BY id", id);
    }

    void event(long id, String type) {
        jdbc.update("""
                INSERT INTO revision_event (submission_id, event_type, commit_sha, build_number, image_digest)
                SELECT id, ?, commit_sha, build_number, image_digest FROM submission WHERE id = ?
                """, type, id);
    }
}
