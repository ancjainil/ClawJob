export type Job = {
  id: string;
  source: string;
  title: string;
  company: string;
  location: string;
  url: string;
  snippet: string;
  postedHint: string;
  firstSeenAt: string;
  lastSeenAt: string;
  status: string;
  notes: string;
  appliedAt: string | null;
};

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || 'http://localhost:8081';

export async function getJobs(q = '', status = '', source = '', directOnly = true, page = 1, pageSize = 50): Promise<Job[]> {
  const params = new URLSearchParams({ q, status, source, directOnly: String(directOnly), page: String(page), pageSize: String(pageSize) });
  const res = await fetch(`${API_BASE}/api/jobs?${params.toString()}`, { cache: 'no-store' });
  if (!res.ok) throw new Error('Failed to fetch jobs');
  return res.json();
}

export async function updateJob(id: string, status: string, notes: string) {
  const res = await fetch(`${API_BASE}/api/jobs/${id}/status`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status, notes })
  });
  if (!res.ok) throw new Error('Failed to update job');
}

export function csvUrl() {
  return `${API_BASE}/api/jobs/export.csv`;
}
