import { ArrowLeft } from 'lucide-react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { PageContainer } from '@/components/layout';
import { EmptyState } from '@/components/feedback';
import { InlineCode, PageTitle, Prose, SessionStatusBadge, Tabs } from '@/components/ui';

const SESSION_TABS = [
  { id: 'overview', label: 'Overview', path: '' },
  { id: 'plan', label: 'Plan review', path: '/plan' },
  { id: 'sources', label: 'Sources', path: '/sources' },
  { id: 'claims', label: 'Claims', path: '/claims' },
  { id: 'report', label: 'Report', path: '/report' },
];

export function SessionRoutePlaceholderPage({
  activeTab = 'overview',
  section = 'Session lifecycle (Phase 2)',
}: {
  activeTab?: string;
  section?: string;
}) {
  const { sessionId = '' } = useParams<{ sessionId: string }>();
  const navigate = useNavigate();

  const handleTabChange = (tabId: string) => {
    const match = SESSION_TABS.find((tab) => tab.id === tabId);
    if (match) {
      navigate(`/sessions/${sessionId}${match.path}`);
    }
  };

  return (
    <PageContainer className="py-10 sm:py-12">
      <Link
        to="/"
        className="inline-flex items-center gap-1.5 text-sm text-ink-secondary no-underline hover:text-ink"
      >
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
        <span>Back to research home</span>
      </Link>

      <div className="mt-5 flex flex-wrap items-start justify-between gap-4">
        <div>
          <PageTitle>Research Session</PageTitle>
          <Prose className="mt-2">
            Route identifier: <InlineCode>{sessionId}</InlineCode>
          </Prose>
        </div>
        <SessionStatusBadge status="draft" />
      </div>

      <Tabs
        items={SESSION_TABS.map(({ id, label }) => ({ id, label }))}
        activeId={activeTab}
        onChange={handleTabChange}
        ariaLabel="Research session sections"
        className="mt-8"
      />

      <div className="mt-6">
        <EmptyState
          title={`${section} not yet built`}
          description="This route shell is wired and ready for its dedicated phase implementation. No mock research results are shown here."
        />
      </div>
    </PageContainer>
  );
}
