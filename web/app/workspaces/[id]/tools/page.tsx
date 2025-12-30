'use client';

import { useEffect, useState } from 'react';
import WorkspaceNav from '../Nav';
import { apiFetch } from '../../../../lib/api';

interface Tool {
  id: string;
  name: string;
  upstream_base_url: string;
  enabled: boolean;
  description?: string;
}

export default function ToolsPage({ params }: { params: { id: string } }) {
  const { id } = params;
  const [tools, setTools] = useState<Tool[]>([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [name, setName] = useState('');
  const [upstream, setUpstream] = useState('');
  const [description, setDescription] = useState('');
  const [testResult, setTestResult] = useState('');

  async function loadTools() {
    setLoading(true);
    setError('');
    const response = await apiFetch(`/v1/workspaces/${id}/tools`);
    if (!response.ok) {
      setError('Failed to load tools');
      setLoading(false);
      return;
    }
    const data = await response.json();
    setTools(data.tools || []);
    setLoading(false);
  }

  useEffect(() => {
    loadTools();
  }, []);

  async function handleAddTool(event: React.FormEvent) {
    event.preventDefault();
    setError('');
    const response = await apiFetch(`/v1/workspaces/${id}/tools`, {
      method: 'POST',
      body: JSON.stringify({ name, upstream_base_url: upstream, description })
    });
    if (!response.ok) {
      setError('Failed to add tool');
      return;
    }
    setName('');
    setUpstream('');
    setDescription('');
    await loadTools();
  }

  async function toggleTool(tool: Tool) {
    await apiFetch(`/v1/tools/${tool.id}`, {
      method: 'PATCH',
      body: JSON.stringify({ enabled: !tool.enabled })
    });
    await loadTools();
  }

  async function testTool(tool: Tool) {
    setTestResult('Testing...');
    const response = await apiFetch(`/v1/tools/${tool.id}/test`, { method: 'POST' });
    const data = await response.json();
    setTestResult(JSON.stringify(data, null, 2));
  }

  return (
    <div>
      <WorkspaceNav id={id} />
      <div className="card">
        <h2>Workspace Tools</h2>
        {loading ? <p>Loading...</p> : null}
        {error && <p style={{ color: '#dc2626' }}>{error}</p>}
        <table className="table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Upstream URL</th>
              <th>Enabled</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {tools.map((tool) => (
              <tr key={tool.id}>
                <td>{tool.name}</td>
                <td>{tool.upstream_base_url}</td>
                <td>{tool.enabled ? 'Yes' : 'No'}</td>
                <td>
                  <button className="secondary" onClick={() => testTool(tool)}>Test</button>{' '}
                  <button onClick={() => toggleTool(tool)}>{tool.enabled ? 'Disable' : 'Enable'}</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card">
        <h3>Add Tool</h3>
        <form onSubmit={handleAddTool}>
          <div className="field">
            <label>Name</label>
            <input value={name} onChange={(e) => setName(e.target.value)} required />
          </div>
          <div className="field">
            <label>Upstream Base URL</label>
            <input value={upstream} onChange={(e) => setUpstream(e.target.value)} required />
          </div>
          <div className="field">
            <label>Description</label>
            <input value={description} onChange={(e) => setDescription(e.target.value)} />
          </div>
          <button type="submit">Add Tool</button>
        </form>
      </div>

      {testResult && (
        <div className="card">
          <h3>Test Result</h3>
          <pre>{testResult}</pre>
        </div>
      )}
    </div>
  );
}
