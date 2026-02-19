"use client";

import { useEffect, useState } from 'react';
import JobTable from '../components/JobTable';
import { csvUrl, getJobs, Job } from '../lib/api';

export default function Page() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [q, setQ] = useState('');
  const [status, setStatus] = useState('');
  const [source, setSource] = useState('');
  const [directOnly, setDirectOnly] = useState(true);
  const [page, setPage] = useState(1);
  const pageSize = 50;

  const sources = ['', 'linkedin', 'indeed', 'glassdoor', 'wellfound', 'monster', 'ziprecruiter', 'workopolis', 'jobbank', 'greenhouse', 'lever'];

  async function load(p = page) {
    const data = await getJobs(q, status, source, directOnly, p, pageSize);
    setJobs(data);
  }

  useEffect(() => { load(1); setPage(1); }, [directOnly, q, status, source]);

  return (
    <main className="container">
      <div className="card">
        <h1>Job Tracker (Canada • All Tech Roles)</h1>
        <div className="toolbar">
          <input className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search title/snippet" />
          <select className="select" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All statuses</option>
            <option value="new">new</option>
            <option value="saved">saved</option>
            <option value="applied">applied</option>
            <option value="rejected">rejected</option>
          </select>
          <select className="select" value={source} onChange={(e) => setSource(e.target.value)}>
            {sources.map((s) => <option key={s} value={s}>{s === '' ? 'All sources' : s}</option>)}
          </select>
          <label style={{display:'flex',alignItems:'center',gap:8,padding:'0 6px'}}>
            <input type="checkbox" checked={directOnly} onChange={(e)=>setDirectOnly(e.target.checked)} />
            Direct postings only
          </label>
          <button className="btn" onClick={() => load(page)}>Refresh</button>
          <a className="btn" href={csvUrl()}>Export CSV</a>
        </div>
        <JobTable jobs={jobs} onUpdated={() => load(page)} />
        <div className="toolbar" style={{marginTop:12}}>
          <button className="btn" onClick={() => { const np = Math.max(1, page - 1); setPage(np); load(np); }} disabled={page === 1}>Prev</button>
          <span style={{padding:'8px 10px'}}>Page {page}</span>
          <button className="btn" onClick={() => { const np = page + 1; setPage(np); load(np); }} disabled={jobs.length < pageSize}>Next</button>
        </div>
      </div>
    </main>
  );
}
