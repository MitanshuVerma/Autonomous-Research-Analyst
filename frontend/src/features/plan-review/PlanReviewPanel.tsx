import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, CheckCircle2, Plus, Save, ShieldCheck, X } from 'lucide-react';
import { useEffect, useState } from 'react';
import { ApiError } from '@/api/client';
import { approvePlan, getPlan, updatePlan } from '@/api/plans';
import { queryKeys } from '@/api/queryKeys';
import { ErrorState } from '@/components/feedback';
import {
  Badge,
  Button,
  Dialog,
  FieldError,
  Input,
  SectionTitle,
  Skeleton,
  SkeletonText,
} from '@/components/ui';
import {
  MAX_SUB_QUESTIONS,
  MIN_SUB_QUESTIONS,
  type PlanSubQuestion,
  type ResearchPlan,
  type ResearchPlanPayload,
} from '@/types/plan';
import { SubQuestionEditor } from './SubQuestionEditor';
import {
  hasPlanErrors,
  normalizePlanPayload,
  validatePlan,
  type PlanValidationErrors,
} from './validation';

function formatApprovedTime(iso: string): string {
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function createSubQuestion(existing: PlanSubQuestion[]): PlanSubQuestion {
  const nextNum = existing.length + 1;
  return {
    id: `sq_${String(nextNum).padStart(2, '0')}_${Date.now().toString(36).slice(-3)}`,
    question: '',
    search_queries: [''],
    source_types: ['academic', 'web'],
    inclusion_criteria: [],
    exclusion_criteria: [],
    display_order: existing.length,
  };
}

export function PlanReviewPanel({ sessionId }: { sessionId: string }) {
  const queryClient = useQueryClient();

  const planQuery = useQuery({
    queryKey: queryKeys.sessions.plan(sessionId),
    queryFn: ({ signal }) => getPlan(sessionId, signal),
    enabled: Boolean(sessionId),
    retry: 1,
  });

  const [draft, setDraft] = useState<ResearchPlanPayload | null>(null);
  const [isDirty, setIsDirty] = useState(false);
  const [validationErrors, setValidationErrors] = useState<PlanValidationErrors>({
    subQuestions: {},
  });
  const [approveDialogOpen, setApproveDialogOpen] = useState(false);
  const [saveNotice, setSaveNotice] = useState<string | null>(null);

  useEffect(() => {
    if (planQuery.data && !isDirty) {
      setDraft(structuredClone(planQuery.data.plan_json));
    }
  }, [planQuery.data, isDirty]);

  const saveMutation = useMutation({
    mutationFn: (payload: ResearchPlanPayload) => updatePlan(sessionId, { plan_json: payload }),
    onSuccess: (updated: ResearchPlan) => {
      queryClient.setQueryData(queryKeys.sessions.plan(sessionId), updated);
      setDraft(structuredClone(updated.plan_json));
      setIsDirty(false);
      setValidationErrors({ subQuestions: {} });
      setSaveNotice(`Saved plan v${updated.version}.`);
    },
  });

  const approveMutation = useMutation({
    mutationFn: () => approvePlan(sessionId),
    onSuccess: (response) => {
      queryClient.setQueryData(queryKeys.sessions.plan(sessionId), response.plan);
      void queryClient.invalidateQueries({ queryKey: queryKeys.sessions.detail(sessionId) });
      setDraft(structuredClone(response.plan.plan_json));
      setIsDirty(false);
      setApproveDialogOpen(false);
      setSaveNotice(null);
    },
  });

  if (planQuery.isPending) {
    return (
      <div aria-busy="true" className="space-y-4">
        <Skeleton className="h-20 w-full" />
        <Skeleton className="h-44 w-full" />
        <div className="rounded-[6px] border border-border-subtle bg-surface p-5">
          <SkeletonText lines={3} />
        </div>
      </div>
    );
  }

  if (planQuery.isError) {
    const message =
      planQuery.error instanceof ApiError
        ? planQuery.error.userMessage
        : 'Unable to load or generate the research plan.';

    return (
      <ErrorState
        title="Plan generation unavailable"
        message={message}
        onRetry={() => void planQuery.refetch()}
        retryLabel="Retry plan generation"
      />
    );
  }

  const plan = planQuery.data;
  const currentDraft = draft ?? plan.plan_json;
  const isApproved = Boolean(plan.approved_at);
  const busy = saveMutation.isPending || approveMutation.isPending;

  const updateDraft = (next: ResearchPlanPayload) => {
    setDraft(next);
    setIsDirty(true);
    setSaveNotice(null);
  };

  const handleSave = () => {
    const errors = validatePlan(currentDraft);
    setValidationErrors(errors);
    if (hasPlanErrors(errors)) return;
    saveMutation.mutate(normalizePlanPayload(currentDraft));
  };

  const handleDiscard = () => {
    setDraft(structuredClone(plan.plan_json));
    setIsDirty(false);
    setValidationErrors({ subQuestions: {} });
    setSaveNotice(null);
  };

  const handleMove = (index: number, delta: -1 | 1) => {
    const target = index + delta;
    if (target < 0 || target >= currentDraft.sub_questions.length) return;
    const next = [...currentDraft.sub_questions];
    const [item] = next.splice(index, 1);
    if (!item) return;
    next.splice(target, 0, item);
    updateDraft({
      ...currentDraft,
      sub_questions: next.map((sq, idx) => ({ ...sq, display_order: idx })),
    });
  };

  const handleDelete = (index: number) => {
    if (currentDraft.sub_questions.length <= MIN_SUB_QUESTIONS) return;
    const next = currentDraft.sub_questions
      .filter((_, idx) => idx !== index)
      .map((sq, idx) => ({ ...sq, display_order: idx }));
    updateDraft({ ...currentDraft, sub_questions: next });
  };

  const handleAddSubQuestion = () => {
    if (currentDraft.sub_questions.length >= MAX_SUB_QUESTIONS) return;
    updateDraft({
      ...currentDraft,
      sub_questions: [...currentDraft.sub_questions, createSubQuestion(currentDraft.sub_questions)],
    });
  };

  const saveErrorMessage =
    saveMutation.error instanceof ApiError
      ? saveMutation.error.userMessage
      : saveMutation.isError
        ? 'Could not save plan edits.'
        : null;

  const approveErrorMessage =
    approveMutation.error instanceof ApiError
      ? approveMutation.error.userMessage
      : approveMutation.isError
        ? 'Could not approve the plan.'
        : null;

  return (
    <div className="space-y-6">
      {/* Plan header & explicit approval gate notice */}
      <div className="veritas-card-surface rounded-[6px] border border-border-subtle bg-surface/90 p-5 backdrop-blur-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2.5">
              <SectionTitle>Research plan</SectionTitle>
              <Badge tone="neutral">v{plan.version}</Badge>
              {isApproved ? (
                <Badge tone="supported" icon={<CheckCircle2 className="h-3.5 w-3.5" />}>
                  Approved
                </Badge>
              ) : (
                <Badge tone="disputed" icon={<AlertTriangle className="h-3.5 w-3.5" />}>
                  Awaiting approval
                </Badge>
              )}
              {isDirty && !isApproved && <Badge tone="review">Unsaved changes</Badge>}
            </div>

            <p className="max-w-[70ch] font-serif text-[0.975rem] text-ink-secondary">
              {currentDraft.research_question}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {!isApproved && isDirty && (
              <Button variant="ghost" size="sm" onClick={handleDiscard} disabled={busy}>
                Discard
              </Button>
            )}
            {!isApproved && (
              <Button
                variant="secondary"
                size="sm"
                onClick={handleSave}
                disabled={busy || !isDirty}
                isLoading={saveMutation.isPending}
                leftIcon={<Save className="h-3.5 w-3.5" />}
              >
                Save plan
              </Button>
            )}
            {!isApproved && (
              <Button
                variant="primary"
                size="sm"
                onClick={() => {
                  const errors = validatePlan(currentDraft);
                  setValidationErrors(errors);
                  if (!hasPlanErrors(errors)) {
                    setApproveDialogOpen(true);
                  }
                }}
                disabled={busy || isDirty}
                isLoading={approveMutation.isPending}
                title={isDirty ? 'Save your plan edits before approving' : undefined}
                leftIcon={<ShieldCheck className="h-3.5 w-3.5" />}
              >
                Approve plan
              </Button>
            )}
          </div>
        </div>

        <div className="mt-4 border-t border-white/[0.08] pt-3.5 text-xs leading-relaxed text-ink-secondary">
          {isApproved ? (
            <p className="text-supported">
              Plan approved on {formatApprovedTime(plan.approved_at!)} — this plan is now read-only.
            </p>
          ) : (
            <p>
              Searches begin <strong className="font-medium text-ink">only after</strong> you save
              any edits and explicitly approve this plan.
            </p>
          )}
        </div>

        {saveNotice && (
          <p role="status" className="mt-2 text-xs font-medium text-supported">
            {saveNotice}
          </p>
        )}
      </div>

      {saveErrorMessage && (
        <ErrorState title="Could not save plan edits" message={saveErrorMessage} />
      )}
      {approveErrorMessage && (
        <ErrorState title="Could not approve plan" message={approveErrorMessage} />
      )}
      {validationErrors.general && <FieldError>{validationErrors.general}</FieldError>}

      {/* Scope assumptions */}
      <section aria-labelledby="assumptions-heading" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 id="assumptions-heading" className="font-serif text-base font-medium text-ink">
            Planning assumptions
          </h3>
          {!isApproved && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() =>
                updateDraft({
                  ...currentDraft,
                  scope_assumptions: [...currentDraft.scope_assumptions, ''],
                })
              }
              leftIcon={<Plus className="h-3.5 w-3.5" />}
            >
              Add assumption
            </Button>
          )}
        </div>

        {currentDraft.scope_assumptions.length === 0 ? (
          <p className="text-sm text-ink-muted">No planning assumptions listed.</p>
        ) : (
          <div className="space-y-2">
            {currentDraft.scope_assumptions.map((assumption, idx) =>
              isApproved ? (
                <p
                  key={idx}
                  className="rounded-[4px] border border-border-subtle bg-surface/65 px-3.5 py-2 text-sm text-ink-secondary"
                >
                  {assumption}
                </p>
              ) : (
                <div key={idx} className="flex items-center gap-2">
                  <Input
                    value={assumption}
                    aria-label={`Planning assumption ${idx + 1}`}
                    onChange={(event) => {
                      const next = currentDraft.scope_assumptions.map((item, i) =>
                        i === idx ? event.target.value : item,
                      );
                      updateDraft({ ...currentDraft, scope_assumptions: next });
                    }}
                    className="min-h-9 rounded-[4px] bg-surface/75 text-sm"
                  />
                  <button
                    type="button"
                    onClick={() => {
                      const next = currentDraft.scope_assumptions.filter((_, i) => i !== idx);
                      updateDraft({ ...currentDraft, scope_assumptions: next });
                    }}
                    aria-label={`Remove planning assumption ${idx + 1}`}
                    className="inline-flex h-8 w-8 shrink-0 cursor-pointer items-center justify-center rounded-[4px] text-ink-muted hover:bg-contradicted-bg hover:text-contradicted"
                  >
                    <X className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </div>
              ),
            )}
          </div>
        )}
      </section>

      {/* Sub-questions */}
      <section aria-labelledby="sub-questions-heading" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 id="sub-questions-heading" className="font-serif text-base font-medium text-ink">
              Sub-questions ({currentDraft.sub_questions.length})
            </h3>
            <p className="mt-0.5 text-xs text-ink-muted">
              Keep between {MIN_SUB_QUESTIONS} and {MAX_SUB_QUESTIONS} focused sub-questions.
            </p>
          </div>

          {!isApproved && (
            <Button
              variant="secondary"
              size="sm"
              onClick={handleAddSubQuestion}
              disabled={currentDraft.sub_questions.length >= MAX_SUB_QUESTIONS || busy}
              leftIcon={<Plus className="h-3.5 w-3.5" />}
            >
              Add sub-question
            </Button>
          )}
        </div>

        <div className="space-y-4">
          {currentDraft.sub_questions.map((sq, index) => (
            <SubQuestionEditor
              key={sq.id}
              subQuestion={sq}
              index={index}
              total={currentDraft.sub_questions.length}
              readOnly={isApproved}
              canDelete={currentDraft.sub_questions.length > MIN_SUB_QUESTIONS}
              errors={validationErrors.subQuestions[sq.id]}
              onChange={(nextSq) => {
                const next = currentDraft.sub_questions.map((item, i) =>
                  i === index ? nextSq : item,
                );
                updateDraft({ ...currentDraft, sub_questions: next });
              }}
              onMoveUp={() => handleMove(index, -1)}
              onMoveDown={() => handleMove(index, 1)}
              onDelete={() => handleDelete(index)}
            />
          ))}
        </div>
      </section>

      <Dialog
        open={approveDialogOpen}
        onClose={() => {
          if (!approveMutation.isPending) setApproveDialogOpen(false);
        }}
        title="Approve plan and start research?"
        description="Once approved, the plan becomes read-only and Veritas Research will begin searching configured providers."
        footer={
          <>
            <Button
              variant="ghost"
              onClick={() => setApproveDialogOpen(false)}
              disabled={approveMutation.isPending}
            >
              Continue editing
            </Button>
            <Button
              variant="primary"
              isLoading={approveMutation.isPending}
              disabled={approveMutation.isPending}
              onClick={() => {
                if (!approveMutation.isPending) {
                  approveMutation.mutate();
                }
              }}
            >
              Confirm & start searches
            </Button>
          </>
        }
      >
        <p className="text-sm leading-relaxed text-ink-secondary">
          Approving <span className="font-medium text-ink">plan v{plan.version}</span> will run
          searches for{' '}
          <span className="font-medium text-ink tabular-nums">
            {currentDraft.sub_questions.length} sub-questions
          </span>
          . No provider searches run before you confirm.
        </p>
      </Dialog>
    </div>
  );
}
