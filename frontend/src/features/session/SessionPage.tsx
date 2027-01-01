import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, ArrowRight, RefreshCw } from 'lucide-react';
import { motion } from 'motion/react';
import { useEffect, useRef } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ApiError } from '@/api/client';
import { queryKeys } from '@/api/queryKeys';
import { cancelSession, getSession } from '@/api/sessions';
import { EmptyState, ErrorState } from '@/components/feedback';
import { PageContainer } from '@/components/layout';
import {
  Button,
  Card,
  CardBody,
  CardHeader,
  SectionTitle,
  Skeleton,
  SkeletonText,
  Tabs,
} from '@/components/ui';
import { ClaimsPanel } from '@/features/claims';
import { PlanReviewPanel } from '@/features/plan-review';
import { ProgressPanel } from '@/features/progress';
import { ReportPanel } from '@/features/report';
import { SourcesPanel } from '@/features/sources';
import { EASE_OUT } from '@/lib/motion';
import { SessionHeader } from './SessionHeader';

const SESSION_TABS = [
  { id: 'overview', label: 'Overview', path: '' },
  { id: 'plan', label: 'Plan review', path: '/plan' },
  { id: 'sources', label: 'Sources', path: '/sources' },
  { id: 'claims', label: 'Claims', path: '/claims' },
  { id: 'report', label: 'Report', path: '/report' },
];

const ACTIVE_POLL_STATUSES = new Set([
  'planning',
  'searching',
  'extracting',
  'verifying',
  'gap_searching',
  'generating_report',
]);

export function SessionPage({
  activeTab = 'overview',
  sectionLabel,
}: {
  activeTab?: string;
  sectionLabel?: string;
}) {
  const { sessionId = '' } = useParams<{ sessionId: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const sessionQuery = useQuery({
    queryKey: queryKeys.sessions.detail(sessionId),
    queryFn: ({ signal }) => getSession(sessionId, signal),
    enabled: Boolean(sessionId),
    refetchInterval: (query) =>
      query.state.data && ACTIVE_POLL_STATUSES.has(query.state.data.status) ? 2500 : false,
    retry: (failureCount, error) => {
      if (error instanceof ApiError && error.status === 404) return false;
      return failureCount < 1;
    },
  });

  const lastStatusRef = useRef<string | null>(null);
  const currentStatus = sessionQuery.data?.status ?? null;
  useEffect(() => {
    if (!sessionId || !currentStatus) return;
    if (lastStatusRef.current !== null && lastStatusRef.current !== currentStatus) {
      void queryClient.invalidateQueries({ queryKey: queryKeys.sessions.sources(sessionId) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.sessions.claims(sessionId) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.sessions.report(sessionId) });
    }
    lastStatusRef.current = currentStatus;
  }, [sessionId, currentStatus, queryClient]);

  const cancelMutation = useMutation({
    mutationFn: () => cancelSession(sessionId),
    onSuccess: (updated) => {
      queryClient.setQueryData(queryKeys.sessions.detail(sessionId), updated);
    },
  });

  const handleTabChange = (tabId: string) => {
    const match = SESSION_TABS.find((tab) => tab.id === tabId);
    if (match) {
      navigate(`/sessions/${encodeURIComponent(sessionId)}${match.path}`);
    }
  };

  if (sessionQuery.isPending) {
    return (
      <PageContainer className="py-10 sm:py-12" aria-busy="true">
        <Skeleton className="h-4 w-36" />
        <Skeleton className="mt-5 h-9 w-3/4" />
        <Skeleton className="mt-3 h-4 w-64" />
        <div className="mt-8 rounded-[6px] border border-border-subtle bg-surface p-6">
          <SkeletonText lines={4} />
        </div>
      </PageContainer>
    );
  }

  if (sessionQuery.isError) {
    const isNotFound = sessionQuery.error instanceof ApiError && sessionQuery.error.status === 404;
    const message =
      sessionQuery.error instanceof ApiError
        ? sessionQuery.error.userMessage
        : 'Unable to load this research session.';

    return (
      <PageContainer size="narrow" className="py-12">
        <Link
          to="/"
          className="inline-flex items-center gap-1.5 text-sm text-ink-secondary no-underline hover:text-ink"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Back to research home</span>
        </Link>

        <div className="mt-6">
          <ErrorState
            title={isNotFound ? 'Research session not found' : 'Could not load research session'}
            message={message}
            onRetry={isNotFound ? undefined : () => void sessionQuery.refetch()}
          />
        </div>

        <div className="mt-6">
          <Link to="/" className="no-underline">
            <Button variant="primary">Start a new research session</Button>
          </Link>
        </div>
      </PageContainer>
    );
  }

  const session = sessionQuery.data;
  const cancelError =
    cancelMutation.error instanceof ApiError
      ? cancelMutation.error.userMessage
      : cancelMutation.isError
        ? 'Could not cancel this session.'
        : null;

  return (
    <PageContainer className="pt-16 pb-12 lg:pt-12">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/"
          className="inline-flex items-center gap-1.5 text-sm text-ink-secondary no-underline hover:text-ink"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Back to research home</span>
        </Link>

        <Button
          variant="ghost"
          size="sm"
          onClick={() => void sessionQuery.refetch()}
          isLoading={sessionQuery.isFetching}
          leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
        >
          Refresh status
        </Button>
      </div>

      <div className="mt-6">
        <SessionHeader
          session={session}
          onCancel={() => cancelMutation.mutate()}
          isCancelling={cancelMutation.isPending}
          cancelError={cancelError}
        />
      </div>

      <Tabs
        items={SESSION_TABS.map(({ id, label }) => ({ id, label }))}
        activeId={activeTab}
        onChange={handleTabChange}
        ariaLabel="Research session sections"
        className="mt-8"
      />

      <motion.div
        key={activeTab}
        initial={{ opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.22, ease: EASE_OUT }}
        className="mt-6"
      >
        {activeTab === 'overview' ? (
          <div className="space-y-6">
            <Card>
              <CardHeader>
                <SectionTitle>Session scope</SectionTitle>
              </CardHeader>
              <CardBody>
                <dl className="grid gap-x-8 gap-y-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
                  <div>
                    <dt className="text-xs font-medium text-ink-muted">Source types</dt>
                    <dd className="mt-1 capitalize text-ink">
                      {session.scope_config.source_types.join(', ') || 'Not specified'}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs font-medium text-ink-muted">Date range</dt>
                    <dd className="mt-1 text-ink tabular-nums">
                      {session.scope_config.date_from || 'Any'} –{' '}
                      {session.scope_config.date_to || 'Present'}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs font-medium text-ink-muted">Max sources</dt>
                    <dd className="mt-1 text-ink tabular-nums">
                      {session.scope_config.max_sources}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs font-medium text-ink-muted">Max gap-search rounds</dt>
                    <dd className="mt-1 text-ink tabular-nums">
                      {session.scope_config.max_gap_search_rounds}
                    </dd>
                  </div>
                </dl>

                {session.current_stage && (
                  <p className="mt-5 border-t border-border-subtle pt-4 text-xs text-ink-muted">
                    Current stage:{' '}
                    <span className="font-mono text-ink">{session.current_stage}</span>
                  </p>
                )}

                <div className="mt-5 border-t border-border-subtle pt-4">
                  <Button
                    variant={session.status === 'awaiting_approval' ? 'primary' : 'secondary'}
                    size="sm"
                    onClick={() => handleTabChange('plan')}
                    rightIcon={<ArrowRight className="h-3.5 w-3.5" />}
                  >
                    {session.status === 'awaiting_approval'
                      ? 'Review & approve research plan'
                      : 'View research plan'}
                  </Button>
                </div>
              </CardBody>
            </Card>

            <ProgressPanel
              sessionId={session.id}
              sessionStatus={session.status}
              onSyncSession={() => {
                void queryClient.invalidateQueries({
                  queryKey: queryKeys.sessions.detail(session.id),
                });
              }}
              onEventReceived={(event) => {
                if (
                  event.event_type === 'source.added' ||
                  event.event_type === 'passage.extracted' ||
                  event.event_type === 'gap_search.completed'
                ) {
                  void queryClient.invalidateQueries({
                    queryKey: queryKeys.sessions.sources(session.id),
                  });
                } else if (
                  event.event_type === 'claim.extracted' ||
                  event.event_type === 'claim.verified'
                ) {
                  void queryClient.invalidateQueries({
                    queryKey: queryKeys.sessions.claims(session.id),
                  });
                } else if (
                  event.event_type === 'report.generated' ||
                  event.event_type === 'session.completed' ||
                  event.event_type === 'session.failed'
                ) {
                  void queryClient.invalidateQueries({
                    queryKey: queryKeys.sessions.detail(session.id),
                  });
                  void queryClient.invalidateQueries({
                    queryKey: queryKeys.sessions.report(session.id),
                  });
                }
              }}
            />
          </div>
        ) : activeTab === 'plan' ? (
          <PlanReviewPanel sessionId={session.id} />
        ) : activeTab === 'sources' ? (
          <SourcesPanel
            sessionId={session.id}
            maxGapSearchRounds={session.scope_config.max_gap_search_rounds}
          />
        ) : activeTab === 'claims' ? (
          <ClaimsPanel sessionId={session.id} />
        ) : activeTab === 'report' ? (
          <ReportPanel sessionId={session.id} />
        ) : (
          <EmptyState
            title={`${sectionLabel ?? 'This section'} is queued for a later phase`}
            description="No placeholder or fabricated research data is displayed here."
          />
        )}
      </motion.div>
    </PageContainer>
  );
}
