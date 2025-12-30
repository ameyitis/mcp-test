import Link from 'next/link';

export default function WorkspaceNav({ id }: { id: string }) {
  return (
    <nav>
      <Link href={`/workspaces/${id}/tools`}>Tools</Link>
      <Link href={`/workspaces/${id}/connect`}>Connect</Link>
      <Link href={`/workspaces/${id}/trace`}>Run Trace</Link>
    </nav>
  );
}
