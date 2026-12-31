import { Link, useParams } from 'react-router-dom';

export function SessionRoutePlaceholderPage({
  section = 'Session Overview (Phase 2)',
}: {
  section?: string;
}) {
  const { sessionId } = useParams<{ sessionId: string }>();

  return (
    <main className="mx-auto max-w-4xl px-6 py-12">
      <p className="font-mono text-xs uppercase tracking-wider text-ink-muted">
        Route stub · {section}
      </p>
      <h1 className="mt-2 font-serif text-3xl font-medium text-ink">Research Session</h1>
      <p className="mt-3 font-mono text-sm text-ink-secondary">session_id: {sessionId}</p>
      <Link
        to="/"
        className="mt-6 inline-block text-sm font-medium text-accent underline underline-offset-4 hover:text-accent-hover"
      >
        Back to Veritas Research home
      </Link>
    </main>
  );
}
