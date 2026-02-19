package com.jobsearch.api;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

import java.time.OffsetDateTime;
import java.util.List;

@Repository
public class JobRepository {
  private final JdbcTemplate jdbcTemplate;

  public JobRepository(JdbcTemplate jdbcTemplate) {
    this.jdbcTemplate = jdbcTemplate;
    init();
  }

  private void init() {
    jdbcTemplate.execute("""
      CREATE TABLE IF NOT EXISTS job_meta (
        job_id TEXT PRIMARY KEY,
        status TEXT DEFAULT 'new',
        notes TEXT DEFAULT '',
        applied_at TEXT
      )
      """);
  }

  public List<Job> listJobs(String q, String status, String source, boolean directOnly, int limit, int offset) {
    String sql = """
      SELECT j.id, j.source, j.title, j.company, j.location, j.url, j.snippet, j.posted_hint,
             j.first_seen_at, j.last_seen_at,
             COALESCE(m.status, 'new') AS status,
             COALESCE(m.notes, '') AS notes,
             m.applied_at
      FROM jobs j
      LEFT JOIN job_meta m ON m.job_id = j.id
      WHERE (? = '' OR lower(j.title) LIKE '%' || lower(?) || '%' OR lower(j.snippet) LIKE '%' || lower(?) || '%')
        AND (? = '' OR COALESCE(m.status, 'new') = ?)
        AND (? = '' OR lower(j.source) = lower(?))
        AND (? = 0 OR (
             (lower(j.source) = 'greenhouse' AND instr(lower(j.url), '/jobs/') > 0)
          OR (lower(j.source) = 'lever' AND instr(lower(j.url), '/jobs.lever.co/') > 0 AND instr(lower(j.url), '?') = 0)
          OR (lower(j.source) = 'jobbank' AND instr(lower(j.url), '/jobsearch/jobposting/') > 0)
          OR (lower(j.source) NOT IN ('greenhouse','lever','jobbank','linkedin','indeed','glassdoor','monster','ziprecruiter','workopolis','wellfound'))
        ))
      ORDER BY j.last_seen_at DESC
      LIMIT ? OFFSET ?
      """;

    return jdbcTemplate.query(sql,
      (rs, rowNum) -> new Job(
        rs.getString("id"),
        rs.getString("source"),
        rs.getString("title"),
        rs.getString("company"),
        rs.getString("location"),
        rs.getString("url"),
        rs.getString("snippet"),
        rs.getString("posted_hint"),
        rs.getString("first_seen_at"),
        rs.getString("last_seen_at"),
        rs.getString("status"),
        rs.getString("notes"),
        rs.getString("applied_at")
      ), q, q, q, status, status, source, source, directOnly ? 1 : 0, limit, offset);
  }

  public void updateStatus(String id, String status, String notes) {
    String appliedAt = "applied".equalsIgnoreCase(status) ? OffsetDateTime.now().toString() : null;
    jdbcTemplate.update("""
      INSERT INTO job_meta(job_id, status, notes, applied_at)
      VALUES (?, ?, ?, ?)
      ON CONFLICT(job_id) DO UPDATE SET
        status=excluded.status,
        notes=excluded.notes,
        applied_at=CASE WHEN excluded.status='applied' THEN excluded.applied_at ELSE job_meta.applied_at END
      """, id, status, notes == null ? "" : notes, appliedAt);
  }

  public List<String[]> exportCsvRows() {
    String sql = """
      SELECT j.source, j.title, j.company, j.location, j.url, j.first_seen_at, j.last_seen_at,
             COALESCE(m.status, 'new') AS status,
             COALESCE(m.notes, '') AS notes,
             COALESCE(m.applied_at, '') AS applied_at
      FROM jobs j
      LEFT JOIN job_meta m ON m.job_id = j.id
      ORDER BY j.last_seen_at DESC
      """;
    return jdbcTemplate.query(sql, (rs, rowNum) -> new String[]{
      rs.getString("source"),
      rs.getString("title"),
      rs.getString("company"),
      rs.getString("location"),
      rs.getString("url"),
      rs.getString("first_seen_at"),
      rs.getString("last_seen_at"),
      rs.getString("status"),
      rs.getString("notes"),
      rs.getString("applied_at")
    });
  }
}
