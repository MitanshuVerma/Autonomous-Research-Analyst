import { useMutation } from '@tanstack/react-query';
import {
  ArrowRight,
  FileSearch,
  GitBranch,
  Scale,
  SearchCheck,
  SlidersHorizontal,
  Workflow,
} from 'lucide-react';
import { useInView } from 'motion/react';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { useNavigate, useOutletContext } from 'react-router-dom';
import { ApiError } from '@/api/client';
import { queryKeys } from '@/api/queryKeys';
import { createSession } from '@/api/sessions';
import { ErrorState } from '@/components/feedback';
import { LandingHeroMorph, PageContainer, type AppShellOutletContext } from '@/components/layout';
import { AnimatedContent, BlurText } from '@/components/reactbits';
import {
  Button,
  Dialog,
  FieldError,
  FieldHint,
  FieldLabel,
  Input,
  Textarea,
} from '@/components/ui';
import {
  DEFAULT_SCOPE_CONFIG,
  type ResearchScopeConfig,
  type SourceTypePreference,
} from '@/types/session';
import { recordRecentSession } from './recentSessions';
import {
  DEMO_RESEARCH_QUESTION,
  hasFormErrors,
  MAX_GAP_SEARCH_ROUNDS,
  MAX_QUESTION_LENGTH,
  MAX_SOURCES,
  MIN_SOURCES,
  validateResearchForm,
  type ResearchFormErrors,
} from './validation';

const WORKFLOW_STAGES = [
  {
    id: 'plan',
    label: 'Plan & approve',
    detail: 'Edit sub-questions before any provider search runs.',
    Icon: GitBranch,
  },
  {
    id: 'search',
    label: 'Collect sources',
    detail: 'Tracks metadata-only, abstract-only, and full-text access.',
    Icon: SearchCheck,
  },
  {
    id: 'verify',
    label: 'Verify claims',
    detail: 'Labels each claim supported, contradicted, disputed, or unsupported.',
    Icon: Scale,
  },
  {
    id: 'inspect',
    label: 'Inspect passages',
    detail: 'Opens the exact stored passage linked by stable claim_id.',
    Icon: FileSearch,
  },
];

function formatScopeSummary(scope: ResearchScopeConfig): string {
  const parts: string[] = [];
  if (scope.source_types.length === 1) {
    parts.push(scope.source_types[0] === 'academic' ? 'Academic only' : 'Web only');
  }
  if (scope.date_from || scope.date_to) {
    parts.push(`${scope.date_from || 'Any'} – ${scope.date_to || 'Present'}`);
  }
  if (scope.max_sources !== DEFAULT_SCOPE_CONFIG.max_sources) {
    parts.push(`${scope.max_sources} max sources`);
  }
  if (scope.max_gap_search_rounds !== DEFAULT_SCOPE_CONFIG.max_gap_search_rounds) {
    parts.push(`${scope.max_gap_search_rounds} gap rounds`);
  }
  return parts.join(' · ');
}

export function ResearchHomePage() {
  const navigate = useNavigate();
  const outletContext = useOutletContext<AppShellOutletContext | undefined>();
  const [question, setQuestion] = useState('');
  const [scope, setScope] = useState<ResearchScopeConfig>(DEFAULT_SCOPE_CONFIG);
  const [draftScope, setDraftScope] = useState<ResearchScopeConfig>(DEFAULT_SCOPE_CONFIG);
  const [scopeModalOpen, setScopeModalOpen] = useState(false);
  const [workflowModalOpen, setWorkflowModalOpen] = useState(false);
  const [errors, setErrors] = useState<ResearchFormErrors>({});
  const [scopeErrors, setScopeErrors] = useState<ResearchFormErrors>({});

  const workspaceHeaderRef = useRef<HTMLDivElement | null>(null);
  const workspaceInView = useInView(workspaceHeaderRef, { amount: 0.35 });
  const [headingReplayKey, setHeadingReplayKey] = useState(0);
  const wasInViewRef = useRef(false);

  useEffect(() => {
    if (workspaceInView && !wasInViewRef.current) {
      setHeadingReplayKey((prev) => prev + 1);
    }
    wasInViewRef.current = workspaceInView;
  }, [workspaceInView]);

  useEffect(() => {
    return () => {
      outletContext?.setHeroSettled(true);
    };
  }, [outletContext]);

  const createMutation = useMutation({
    mutationFn: (payload: Parameters<typeof createSession>[0]) => createSession(payload),
    onSuccess: (session) => {
      recordRecentSession({
        id: session.id,
        research_question: session.research_question,
        created_at: session.created_at,
      });
      navigate(`/sessions/${encodeURIComponent(session.id)}`);
    },
    meta: { key: queryKeys.sessions.all },
  });

  const openScopeModal = () => {
    setDraftScope(scope);
    setScopeErrors({});
    setScopeModalOpen(true);
  };

  const handleDraftSourceTypeToggle = (type: SourceTypePreference) => {
    setDraftScope((prev) => {
      const exists = prev.source_types.includes(type);
      const nextTypes = exists
        ? prev.source_types.filter((item) => item !== type)
        : [...prev.source_types, type];
      return { ...prev, source_types: nextTypes };
    });
    if (scopeErrors.sourceTypes) {
      setScopeErrors((prev) => ({ ...prev, sourceTypes: undefined }));
    }
  };

  const handleApplyScope = () => {
    const check = validateResearchForm(DEMO_RESEARCH_QUESTION, draftScope);
    const nextScopeErrors: ResearchFormErrors = {
      dateRange: check.dateRange,
      sourceTypes: check.sourceTypes,
      maxSources: check.maxSources,
    };
    setScopeErrors(nextScopeErrors);
    if (nextScopeErrors.dateRange || nextScopeErrors.sourceTypes || nextScopeErrors.maxSources) {
      return;
    }
    setScope({
      ...draftScope,
      date_from: draftScope.date_from || null,
      date_to: draftScope.date_to || null,
    });
    setScopeModalOpen(false);
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const validationErrors = validateResearchForm(question, scope);
    setErrors(validationErrors);
    if (hasFormErrors(validationErrors)) {
      if (
        validationErrors.dateRange ||
        validationErrors.sourceTypes ||
        validationErrors.maxSources
      ) {
        setDraftScope(scope);
        setScopeErrors({
          dateRange: validationErrors.dateRange,
          sourceTypes: validationErrors.sourceTypes,
          maxSources: validationErrors.maxSources,
        });
        setScopeModalOpen(true);
      }
      return;
    }

    createMutation.mutate({
      research_question: question.trim(),
      scope: {
        ...scope,
        date_from: scope.date_from || null,
        date_to: scope.date_to || null,
      },
    });
  };

  const apiErrorMessage =
    createMutation.error instanceof ApiError
      ? createMutation.error.userMessage
      : 'Unable to create the research session right now.';

  const charCount = question.trim().length;
  const isOverLimit = charCount > MAX_QUESTION_LENGTH;
  const scopeSummary = formatScopeSummary(scope);

  return (
    <>
      <LandingHeroMorph
        sidebarOpen={outletContext?.sidebarOpen ?? true}
        onSettledChange={outletContext?.setHeroSettled}
      />

      <div id="research-workspace" className="min-h-[85svh] scroll-mt-14">
        <PageContainer className="py-16 sm:py-24">
          {/* Header row: "New research session" on the left, Verification workflow trigger on the right */}
          <div className="flex flex-wrap items-start justify-between gap-6">
            <div ref={workspaceHeaderRef} className="veritas-copy-shade min-w-0">
              <div role="heading" aria-level={2}>
                <BlurText
                  key={headingReplayKey}
                  text="New research session"
                  animateBy="words"
                  direction="bottom"
                  effect="blur"
                  delay={120}
                  stepDuration={0.52}
                  blur={14}
                  distance={32}
                  threshold={0.1}
                  trigger="view"
                  focusOnHover
                  className="font-serif text-[2.125rem] font-normal leading-[1.08] tracking-[-0.025em] text-ink sm:text-[2.75rem]"
                />
              </div>

              <AnimatedContent
                trigger="scroll"
                once={false}
                distance={20}
                duration={0.6}
                delay={0.18}
                threshold={0.25}
              >
                <p className="mt-3 max-w-[56ch] text-[0.95rem] leading-relaxed text-ink-secondary">
                  Enter a technical or academic question to generate an editable research plan.
                  Collected claims are checked directly against stored source passages.
                </p>
              </AnimatedContent>
            </div>

            <div className="shrink-0 pt-1">
              <Button
                variant="secondary"
                size="md"
                onClick={() => setWorkflowModalOpen(true)}
                leftIcon={<Workflow className="h-4 w-4" />}
              >
                Verification workflow
              </Button>
            </div>
          </div>

          {/* Centered GPT-style research query box */}
          <AnimatedContent
            trigger="scroll"
            once={false}
            distance={26}
            duration={0.62}
            delay={0.15}
            className="mx-auto mt-14 max-w-3xl"
          >
            <div className="veritas-glass-card rounded-[6px] p-5 sm:p-6">
              <form onSubmit={handleSubmit} noValidate className="space-y-5">
                <div className="space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <FieldLabel htmlFor="research-question-input">Research question</FieldLabel>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => {
                        setQuestion(DEMO_RESEARCH_QUESTION);
                        setErrors((prev) => ({ ...prev, question: undefined }));
                      }}
                    >
                      Use example question
                    </Button>
                  </div>

                  <Textarea
                    id="research-question-input"
                    name="research_question"
                    rows={5}
                    value={question}
                    hasError={Boolean(errors.question)}
                    aria-describedby={
                      errors.question ? 'question-error question-hint' : 'question-hint'
                    }
                    placeholder="Ask a specific academic or technical research question…"
                    onChange={(event) => {
                      setQuestion(event.target.value);
                      if (errors.question) {
                        setErrors((prev) => ({ ...prev, question: undefined }));
                      }
                    }}
                    disabled={createMutation.isPending}
                    className="rounded-[4px] bg-paper/75 text-[0.95rem] focus-visible:bg-paper/90"
                  />

                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <FieldHint id="question-hint">
                      Full searches begin only after you approve the generated plan.
                    </FieldHint>
                    <span
                      className={`shrink-0 font-mono text-xs tabular-nums ${
                        isOverLimit ? 'font-medium text-contradicted' : 'text-ink-muted'
                      }`}
                    >
                      {charCount.toLocaleString()} / {MAX_QUESTION_LENGTH.toLocaleString()}
                    </span>
                  </div>

                  {errors.question && (
                    <FieldError id="question-error">{errors.question}</FieldError>
                  )}
                </div>

                {createMutation.isError && (
                  <ErrorState
                    title="Could not create session"
                    message={apiErrorMessage}
                    onRetry={() => {
                      const validationErrors = validateResearchForm(question, scope);
                      if (!hasFormErrors(validationErrors)) {
                        createMutation.mutate({
                          research_question: question.trim(),
                          scope: {
                            ...scope,
                            date_from: scope.date_from || null,
                            date_to: scope.date_to || null,
                          },
                        });
                      }
                    }}
                    retryLabel="Retry submission"
                  />
                )}

                <div className="flex flex-wrap items-center justify-between gap-4 border-t border-white/[0.08] pt-4">
                  <div className="flex flex-wrap items-center gap-3">
                    <Button
                      variant="secondary"
                      size="md"
                      onClick={openScopeModal}
                      disabled={createMutation.isPending}
                      leftIcon={<SlidersHorizontal className="h-3.5 w-3.5" />}
                    >
                      Add more scope preferences
                    </Button>
                    {scopeSummary && (
                      <span className="text-xs text-ink-secondary">{scopeSummary}</span>
                    )}
                  </div>

                  <Button
                    type="submit"
                    variant="primary"
                    size="lg"
                    isLoading={createMutation.isPending}
                    rightIcon={<ArrowRight className="h-4 w-4" />}
                  >
                    {createMutation.isPending ? 'Creating session…' : 'Create research plan'}
                  </Button>
                </div>
              </form>
            </div>
          </AnimatedContent>
        </PageContainer>
      </div>

      {/* Verification workflow popup */}
      <Dialog
        open={workflowModalOpen}
        onClose={() => setWorkflowModalOpen(false)}
        title="Verification workflow"
        description="How Veritas Research plans, collects, verifies, and traces every claim."
        footer={
          <Button variant="primary" onClick={() => setWorkflowModalOpen(false)}>
            Got it
          </Button>
        }
      >
        <ol className="space-y-4">
          {WORKFLOW_STAGES.map(({ id, label, detail, Icon }) => (
            <li key={id} className="flex items-start gap-3.5">
              <div className="mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-[4px] border border-white/10 bg-white/[0.04] text-ink">
                <Icon className="h-4 w-4" aria-hidden="true" />
              </div>
              <div>
                <p className="text-sm font-medium text-ink">{label}</p>
                <p className="mt-0.5 text-[0.8125rem] leading-relaxed text-ink-secondary">
                  {detail}
                </p>
              </div>
            </li>
          ))}
        </ol>
      </Dialog>

      {/* Scope preferences popup */}
      <Dialog
        open={scopeModalOpen}
        onClose={() => setScopeModalOpen(false)}
        title="Scope preferences"
        description="Narrow which sources and bounds are used for this research session."
        footer={
          <div className="flex w-full flex-wrap items-center justify-between gap-2">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setDraftScope(DEFAULT_SCOPE_CONFIG);
                setScopeErrors({});
              }}
            >
              Reset defaults
            </Button>
            <div className="flex items-center gap-2">
              <Button variant="ghost" onClick={() => setScopeModalOpen(false)}>
                Cancel
              </Button>
              <Button variant="primary" onClick={handleApplyScope}>
                Apply preferences
              </Button>
            </div>
          </div>
        }
      >
        <div className="grid gap-5 sm:grid-cols-2">
          <fieldset className="space-y-2 sm:col-span-2">
            <legend className="text-[0.8125rem] font-medium text-ink">
              Preferred source types
            </legend>
            <div className="flex flex-wrap gap-4 pt-1">
              <label className="inline-flex cursor-pointer items-center gap-2 text-sm text-ink">
                <input
                  type="checkbox"
                  checked={draftScope.source_types.includes('academic')}
                  onChange={() => handleDraftSourceTypeToggle('academic')}
                  className="h-4 w-4 accent-[#f4f6f9]"
                />
                <span>Academic papers (arXiv, Semantic Scholar)</span>
              </label>
              <label className="inline-flex cursor-pointer items-center gap-2 text-sm text-ink">
                <input
                  type="checkbox"
                  checked={draftScope.source_types.includes('web')}
                  onChange={() => handleDraftSourceTypeToggle('web')}
                  className="h-4 w-4 accent-[#f4f6f9]"
                />
                <span>Web sources</span>
              </label>
            </div>
            {scopeErrors.sourceTypes && <FieldError>{scopeErrors.sourceTypes}</FieldError>}
          </fieldset>

          <div className="space-y-1.5">
            <FieldLabel htmlFor="modal-date-from">Published from</FieldLabel>
            <Input
              id="modal-date-from"
              type="date"
              value={draftScope.date_from ?? ''}
              hasError={Boolean(scopeErrors.dateRange)}
              onChange={(event) => {
                setDraftScope((prev) => ({
                  ...prev,
                  date_from: event.target.value || null,
                }));
                if (scopeErrors.dateRange) {
                  setScopeErrors((prev) => ({ ...prev, dateRange: undefined }));
                }
              }}
              className="rounded-[4px]"
            />
          </div>

          <div className="space-y-1.5">
            <FieldLabel htmlFor="modal-date-to">Published to</FieldLabel>
            <Input
              id="modal-date-to"
              type="date"
              value={draftScope.date_to ?? ''}
              hasError={Boolean(scopeErrors.dateRange)}
              onChange={(event) => {
                setDraftScope((prev) => ({
                  ...prev,
                  date_to: event.target.value || null,
                }));
                if (scopeErrors.dateRange) {
                  setScopeErrors((prev) => ({ ...prev, dateRange: undefined }));
                }
              }}
              className="rounded-[4px]"
            />
            {scopeErrors.dateRange && <FieldError>{scopeErrors.dateRange}</FieldError>}
          </div>

          <div className="space-y-1.5">
            <FieldLabel htmlFor="modal-max-sources">Maximum sources</FieldLabel>
            <Input
              id="modal-max-sources"
              type="number"
              min={MIN_SOURCES}
              max={MAX_SOURCES}
              value={draftScope.max_sources}
              hasError={Boolean(scopeErrors.maxSources)}
              onChange={(event) => {
                const value = Number(event.target.value);
                setDraftScope((prev) => ({
                  ...prev,
                  max_sources: Number.isFinite(value) ? value : 0,
                }));
                if (scopeErrors.maxSources) {
                  setScopeErrors((prev) => ({ ...prev, maxSources: undefined }));
                }
              }}
              className="rounded-[4px]"
            />
            <FieldHint>
              Between {MIN_SOURCES} and {MAX_SOURCES} deduplicated sources.
            </FieldHint>
            {scopeErrors.maxSources && <FieldError>{scopeErrors.maxSources}</FieldError>}
          </div>

          <div className="space-y-1.5">
            <FieldLabel htmlFor="modal-gap-rounds">Max gap-search rounds</FieldLabel>
            <select
              id="modal-gap-rounds"
              value={draftScope.max_gap_search_rounds}
              onChange={(event) =>
                setDraftScope((prev) => ({
                  ...prev,
                  max_gap_search_rounds: Number(event.target.value),
                }))
              }
              className="min-h-10 w-full rounded-[4px] border border-border-strong bg-surface-muted px-3 py-2 text-sm text-ink transition-colors duration-150 hover:border-white/25 focus-visible:border-accent"
            >
              {Array.from({ length: MAX_GAP_SEARCH_ROUNDS + 1 }, (_, round) => (
                <option key={round} value={round}>
                  {round === 0
                    ? '0 — Initial search only'
                    : `${round} follow-up ${round === 1 ? 'round' : 'rounds'}`}
                </option>
              ))}
            </select>
            <FieldHint>Bounded follow-up rounds for unresolved evidence gaps.</FieldHint>
          </div>
        </div>
      </Dialog>
    </>
  );
}
