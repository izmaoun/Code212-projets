package ma.code212;

import java.util.List;
import java.util.Map;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class PostgresIT {
    static final PostgreSQLContainer<?> DB = new PostgreSQLContainer<>("postgres:16-alpine");
    static final String A = "a".repeat(40);
    static final String B = "b".repeat(40);
    static final String DIGEST = "sha256:" + "1".repeat(64);

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        DB.start();
        registry.add("spring.datasource.url", DB::getJdbcUrl);
        registry.add("spring.datasource.username", DB::getUsername);
        registry.add("spring.datasource.password", DB::getPassword);
    }

    @AfterAll static void stop() {
        DB.stop();
    }

    @Autowired SubmissionApi api;
    @Autowired JdbcTemplate jdbc;
    @Autowired Flyway flyway;
    @Autowired MockMvc http;

    @Test void realPostgresPersistsRevisionAndItsHistory() throws Exception {
        flyway.validate();
        assertTrue(jdbc.queryForObject("SELECT version()", String.class).contains("PostgreSQL 16"));
        long project = id(api.project(new SubmissionApi.Project("Test", "https://example.invalid/repo")));
        long v1 = submit(project, "V1", A, 201);
        long v2 = submit(project, "V2", B, 201);
        submit(project, "Duplicate", B, 409);
        String base = "/api/submissions/" + v2;
        http.perform(get(base)).andExpect(jsonPath("$.commit_sha").value(B));
        build(base, A, true, 409);
        build("/api/submissions/" + v1, A, false, 200);
        build(base, B, true, 200);
        build(base, B, true, 200);
        assertEquals("TO_FIX", api.submission(v1).get("status"));
        assertEquals("VERIFIED", api.submission(v2).get("status"));
        assertEquals(2, api.history(v2).size());
        String provenance = """
                {"commitSha":"%s","buildNumber":42,"imageDigest":"%s","imageRepository":"localhost:5000/code212",
                 "timestamp":"2026-01-01T00:00:00Z"}
                """.formatted(B, DIGEST);
        postJson(base + "/provenance", provenance, 200);
        postJson(base + "/provenance", provenance, 200);
        postJson(base + "/approval", """
                {"imageDigest":"%s","approver":"Encadrant"}
                """.formatted(DIGEST), 200);
        postJson(base + "/recipe", """
                {"deployedDigest":"%s","healthy":true,"analysisPassed":true,"configRevision":"%s"}
                """.formatted(DIGEST, B), 200);
        postJson(base + "/label", """
                {"decision":"ACCEPTE","validator":"Démo"}
                """, 201);
        postJson(base + "/label", """
                {"decision":"ACCEPTE","validator":"Démo"}
                """, 409);
        assertEquals(DIGEST, api.label(v2).get("image_digest"));
        assertEquals(List.of("SUBMITTED", "BUILD_PASSED", "PROVENANCE_RECORDED", "APPROVED", "RECIPE_PASSED", "LABEL_RECORDED"),
                api.history(v2).stream().map(event -> event.get("event_type")).toList());
    }

    private long submit(long project, String version, String sha, int expected) throws Exception {
        postJson("/api/projects/" + project + "/submissions", """
                {"version":"%s","commitSha":"%s","commitAt":"2026-01-01T00:00:00Z"}
                """.formatted(version, sha), expected);
        if (expected != 201) return -1;
        return id(jdbc.queryForMap("SELECT id FROM submission WHERE project_id = ? AND commit_sha = ?", project, sha));
    }

    private void build(String base, String sha, boolean passed, int expected) throws Exception {
        postJson(base + "/build", """
                {"commit":"%s","buildNumber":42,"passed":%s}
                """.formatted(sha, passed), expected);
    }

    private String postJson(String path, String body, int expected) throws Exception {
        return http.perform(post(path).contentType("application/json").content(body))
                .andExpect(status().is(expected)).andReturn().getResponse().getContentAsString();
    }

    private static long id(Map<String, Object> row) {
        return (Long) row.get("id");
    }
}
