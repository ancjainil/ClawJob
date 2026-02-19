package com.jobsearch.api;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.stream.Collectors;

@RestController
@RequestMapping("/api/jobs")
public class JobController {
  private final JobRepository repository;

  public JobController(JobRepository repository) {
    this.repository = repository;
  }

  @GetMapping
  public List<Job> list(
      @RequestParam(defaultValue = "") String q,
      @RequestParam(defaultValue = "") String status,
      @RequestParam(defaultValue = "") String source,
      @RequestParam(defaultValue = "true") boolean directOnly,
      @RequestParam(defaultValue = "1") int page,
      @RequestParam(defaultValue = "50") int pageSize
  ) {
    int size = Math.min(Math.max(pageSize, 1), 200);
    int p = Math.max(page, 1);
    int offset = (p - 1) * size;
    return repository.listJobs(q, status, source, directOnly, size, offset);
  }

  @PatchMapping("/{id}/status")
  public ResponseEntity<Void> updateStatus(@PathVariable String id, @RequestBody JobStatusRequest request) {
    repository.updateStatus(id, request.status(), request.notes());
    return ResponseEntity.noContent().build();
  }

  @GetMapping(value = "/export.csv", produces = "text/csv")
  public ResponseEntity<String> exportCsv() {
    var rows = repository.exportCsvRows();
    String header = "source,title,company,location,url,first_seen,last_seen,status,notes,applied_at";
    String body = rows.stream()
        .map(r -> java.util.Arrays.stream(r).map(JobController::csvEscape).collect(Collectors.joining(",")))
        .collect(Collectors.joining("\n"));

    return ResponseEntity.ok()
        .header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=tracker.csv")
        .contentType(MediaType.parseMediaType("text/csv"))
        .body(header + "\n" + body + "\n");
  }

  private static String csvEscape(String v) {
    if (v == null) return "";
    String escaped = v.replace("\"", "\"\"");
    return "\"" + escaped + "\"";
  }
}
