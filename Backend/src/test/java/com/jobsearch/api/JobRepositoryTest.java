package com.jobsearch.api;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.TestPropertySource;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@TestPropertySource(properties = {
    "spring.datasource.url=jdbc:sqlite:file:testdb?mode=memory&cache=shared",
    "spring.datasource.driver-class-name=org.sqlite.JDBC"
})
class JobRepositoryTest {

  @Autowired
  JdbcTemplate jdbcTemplate;

  @Autowired
  JobRepository repository;

  @BeforeEach
  void setup() {
    jdbcTemplate.execute("DROP TABLE IF EXISTS jobs");
    jdbcTemplate.execute("DROP TABLE IF EXISTS job_meta");
    jdbcTemplate.execute("""
      CREATE TABLE jobs (
        id TEXT PRIMARY KEY,
        source TEXT NOT NULL,
        title TEXT,
        company TEXT,
        location TEXT,
        url TEXT NOT NULL,
        snippet TEXT,
        posted_hint TEXT,
        fetched_at TEXT NOT NULL,
        first_seen_at TEXT NOT NULL,
        last_seen_at TEXT NOT NULL
      )
      """);
    jdbcTemplate.execute("""
      CREATE TABLE job_meta (
        job_id TEXT PRIMARY KEY,
        status TEXT DEFAULT 'new',
        notes TEXT DEFAULT '',
        applied_at TEXT
      )
      """);
    jdbcTemplate.execute("INSERT INTO jobs(id,source,title,company,location,url,snippet,posted_hint,fetched_at,first_seen_at,last_seen_at) VALUES ('1','indeed','Entry','C','Remote','https://x','snippet','','now','now','now')");
    repository.updateStatus("1", "saved", "looks good");
  }

  @Test
  void shouldListJobs() {
    List<Job> jobs = repository.listJobs("entry", "", "", false, 20, 0);
    assertEquals(1, jobs.size());
    assertEquals("saved", jobs.getFirst().status());
  }
}
