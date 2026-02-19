"use client";

import { useMemo, useState } from 'react';
import { Job, updateJob } from '../lib/api';

type Props = { jobs: Job[]; onUpdated: () => Promise<void> };
const statuses = ['new', 'saved', 'applied', 'rejected'];

export default function JobTable({ jobs, onUpdated }: Props) {
  const [saving, setSaving] = useState<string | null>(null);
  const sorted = useMemo(() => jobs, [jobs]);

  async function onStatusChange(job: Job, status: string) {
    setSaving(job.id);
    try {
      await updateJob(job.id, status, job.notes || '');
      await onUpdated();
    } finally {
      setSaving(null);
    }
  }

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Role</th>
            <th>Source</th>
            <th>Last Seen</th>
            <th>Status</th>
            <th>Apply</th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((job) => (
            <tr key={job.id}>
              <td>
                <div className="title">{job.title}</div>
                <div className="sub">{job.company || '—'} • {job.location || '—'}</div>
              </td>
              <td>{job.source}</td>
              <td>{new Date(job.lastSeenAt).toLocaleString()}</td>
              <td>
                <select
                  value={job.status || 'new'}
                  disabled={saving === job.id}
                  onChange={(e) => onStatusChange(job, e.target.value)}
                >
                  {statuses.map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
              </td>
              <td><a className="apply" href={job.url} target="_blank">Open ↗</a></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
