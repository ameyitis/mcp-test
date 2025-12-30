'use client';

import { useState } from 'react';
import { apiFetch, setToken } from '../lib/api';

export default function LoginPage() {
  const [email, setEmail] = useState('admin@example.com');
  const [password, setPassword] = useState('admin123');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function handleLogin(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError('');
    try {
      const response = await apiFetch('/v1/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, password })
      });
      if (!response.ok) {
        throw new Error('Login failed');
      }
      const data = await response.json();
      setToken(data.token);
      const wsResponse = await apiFetch('/v1/workspaces');
      if (!wsResponse.ok) {
        throw new Error('Unable to load workspaces');
      }
      const wsData = await wsResponse.json();
      const first = wsData.workspaces?.[0];
      if (first) {
        window.location.href = `/workspaces/${first.id}/tools`;
      } else {
        setError('No workspaces found');
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="card">
      <h1>MCP Rollout Kit</h1>
      <p>Login to manage your MCP gateway.</p>
      <form onSubmit={handleLogin}>
        <div className="field">
          <label>Email</label>
          <input value={email} onChange={(e) => setEmail(e.target.value)} type="email" />
        </div>
        <div className="field">
          <label>Password</label>
          <input value={password} onChange={(e) => setPassword(e.target.value)} type="password" />
        </div>
        <button type="submit" disabled={loading}>{loading ? 'Signing in...' : 'Login'}</button>
        {error && <p style={{ color: '#dc2626' }}>{error}</p>}
      </form>
    </div>
  );
}
