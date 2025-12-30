'use client';

import { useEffect, useState } from 'react';
import WorkspaceNav from '../Nav';
import { API_BASE_URL, apiFetch, getToken } from '../../../../lib/api';

export default function ConnectPage({ params }: { params: { id: string } }) {
  const { id } = params;
  const [gatewayUrl, setGatewayUrl] = useState('');
  const [token, setToken] = useState('');
  const [snippet, setSnippet] = useState('');
  const [message, setMessage] = useState('');

  useEffect(() => {
    const currentToken = getToken() || '';
    const baseUrl = API_BASE_URL || window.location.origin;
    const gateway = `${baseUrl}/v1/gateway/invoke`;
    setGatewayUrl(gateway);
    setToken(currentToken);
    setSnippet(
      JSON.stringify(
        {
          mcp_gateway_url: gateway,
          workspace_id: id,
          token: `Bearer ${currentToken}`,
          example: {
            tool_name: 'salesforce_cases',
            upstream_path: '/tools/list',
            payload: {}
          }
        },
        null,
        2
      )
    );
  }, [id]);

  async function handleTest() {
    setMessage('Running test...');
    const toolsResponse = await apiFetch(`/v1/workspaces/${id}/tools`);
    if (!toolsResponse.ok) {
      setMessage('Failed to load tools');
      return;
    }
    const { tools } = await toolsResponse.json();
    const tool = tools.find((item: { enabled: boolean }) => item.enabled);
    if (!tool) {
      setMessage('No enabled tool to test');
      return;
    }
    const invokeResponse = await apiFetch('/v1/gateway/invoke', {
      method: 'POST',
      body: JSON.stringify({
        workspace_id: id,
        tool_name: tool.name,
        upstream_path: '/tools/list',
        payload: {}
      })
    });
    if (!invokeResponse.ok) {
      setMessage(`Test failed: ${invokeResponse.status}`);
      return;
    }
    setMessage('End-to-end test passed');
  }

  function handleCopy(value: string) {
    navigator.clipboard.writeText(value);
    setMessage('Copied to clipboard');
  }

  return (
    <div>
      <WorkspaceNav id={id} />
      <div className="card">
        <h2>Connect Host</h2>
        <p>Gateway base URL:</p>
        <pre>{gatewayUrl}</pre>
        <button className="secondary" onClick={() => handleCopy(token)}>Copy JWT Token</button>{' '}
        <button className="secondary" onClick={() => handleCopy(snippet)}>Copy Config Snippet</button>
      </div>

      <div className="card">
        <h3>Config Snippet</h3>
        <pre>{snippet}</pre>
      </div>

      <div className="card">
        <button onClick={handleTest}>Test end-to-end</button>
        {message && <p>{message}</p>}
      </div>
    </div>
  );
}
