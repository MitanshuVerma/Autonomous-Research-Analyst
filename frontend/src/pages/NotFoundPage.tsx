import { Link } from 'react-router-dom';

export function NotFoundPage() {
  return (
    <main className="mx-auto max-w-4xl px-6 py-16">
      <p className="font-mono text-xs uppercase tracking-wider text-ink-muted">404</p>
      <h1 className="mt-2 font-serif text-3xl font-medium text-ink">Page not found</h1>
      <p className="mt-3 text-sm text-ink-secondary">
        The requested route does not exist in this research workspace.
      </p>
      <Link
        to="/"
        className="mt-6 inline-block text-sm font-medium text-accent underline underline-offset-4 hover:text-accent-hover"
      >
        Return home
      </Link>
    </main>
  );
}
