'use client';

import { useEffect, useState } from 'react';
import WorkspaceNav from '../Nav';
import { apiFetch } from '../../../../lib/api';

interface Invocation {
  id: string;
  created_at: string;
  tool_name: string;
  upstream_path: string;
  response_status: number;
  latency_ms: number;
  error?: string | null;
  response_snippet?: string | null;
}

export default function TracePage({ params }: { params: { id: string } }) {
  const { id } = params;
  const [invocations, setInvocations] = useState<Invocation[]>([]);
  const [statusFilter, setStatusFilter] = useState('');

  async function loadInvocations() {
    const response = await apiFetch(`/v1/workspaces/${id}/invocations?limit=50`);
    if (!response.ok) {
      return;
    }
    const data = await response.json();
    setInvocations(data.invocations || []);
  }

  useEffect(() => {
    loadInvocations();
  }, []);

  const filtered = statusFilter
    ? invocations.filter((inv) => String(inv.response_status) === statusFilter)
    : invocations;

  return (
    <div>
      <WorkspaceNav id={id} />
      <div className="card">
        <h2>Run Trace</h2>
        <div className="field">
          <label>Status Filter</label>
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All</option>
            <option value="200">200</option>
            <option value="400">400</option>
            <option value="401">401</option>
            <option value="403">403</option>
            <option value="500">500</option>
            <option value="502">502</option>
          </select>
        </div>
        <table className="table">
          <thead>
            <tr>
              <th>Time</th>
              <th>Tool</th>
              <th>Path</th>
              <th>Status</th>
              <th>Latency</th>
              <th>Snippet</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((inv) => (
              <tr key={inv.id}>
                <td>{new Date(inv.created_at).toLocaleString()}</td>
                <td>{inv.tool_name}</td>
                <td>{inv.upstream_path}</td>
                <td><span className="badge">{inv.response_status}</span></td>
                <td>{inv.latency_ms}ms</td>
                <td style={{ maxWidth: 240 }}>
                  <div style={{ whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                    {inv.response_snippet || inv.error || ''}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
