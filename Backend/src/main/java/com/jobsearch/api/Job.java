package com.jobsearch.api;

public record Job(
    String id,
    String source,
    String title,
    String company,
    String location,
    String url,
    String snippet,
    String postedHint,
    String firstSeenAt,
    String lastSeenAt,
    String status,
    String notes,
    String appliedAt
) {}
