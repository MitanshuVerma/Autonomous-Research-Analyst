import { ArrowDown, ArrowUp, ChevronDown, Plus, Trash2, X } from 'lucide-react';
import { AnimatePresence, motion } from 'motion/react';
import { useState } from 'react';
import { Button, FieldError, FieldLabel, Input, Textarea } from '@/components/ui';
import { EASE_OUT } from '@/lib/motion';
import type { PlanSubQuestion } from '@/types/plan';
import type { SourceTypePreference } from '@/types/session';
import type { SubQuestionErrors } from './validation';

export function SubQuestionEditor({
  subQuestion,
  index,
  total,
  readOnly,
  canDelete,
  errors,
  onChange,
  onMoveUp,
  onMoveDown,
  onDelete,
}: {
  subQuestion: PlanSubQuestion;
  index: number;
  total: number;
  readOnly: boolean;
  canDelete: boolean;
  errors?: SubQuestionErrors;
  onChange: (next: PlanSubQuestion) => void;
  onMoveUp: () => void;
  onMoveDown: () => void;
  onDelete: () => void;
}) {
  const [showCriteria, setShowCriteria] = useState(false);

  const toggleSourceType = (type: SourceTypePreference) => {
    const exists = subQuestion.source_types.includes(type);
    const nextTypes = exists
      ? subQuestion.source_types.filter((item) => item !== type)
      : [...subQuestion.source_types, type];
    onChange({ ...subQuestion, source_types: nextTypes });
  };

  const updateListItem = (
    field: 'search_queries' | 'inclusion_criteria' | 'exclusion_criteria',
    itemIndex: number,
    value: string,
  ) => {
    const nextList = subQuestion[field].map((item, idx) => (idx === itemIndex ? value : item));
    onChange({ ...subQuestion, [field]: nextList });
  };

  const addListItem = (field: 'search_queries' | 'inclusion_criteria' | 'exclusion_criteria') => {
    onChange({ ...subQuestion, [field]: [...subQuestion[field], ''] });
  };

  const removeListItem = (
    field: 'search_queries' | 'inclusion_criteria' | 'exclusion_criteria',
    itemIndex: number,
  ) => {
    const nextList = subQuestion[field].filter((_, idx) => idx !== itemIndex);
    onChange({ ...subQuestion, [field]: nextList });
  };

  return (
    <article
      aria-label={`Sub-question ${index + 1}`}
      className="veritas-card-surface rounded-[6px] border border-border-subtle bg-surface/90 p-5 backdrop-blur-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3">
        <div className="flex items-center gap-2.5">
          <span className="inline-flex h-6 min-w-6 items-center justify-center rounded-[4px] border border-white/12 bg-white/[0.05] px-1.5 font-mono text-[11px] font-medium text-ink tabular-nums">
            {index + 1}
          </span>
          <span className="font-mono text-[11px] text-ink-muted">{subQuestion.id}</span>
        </div>

        {!readOnly && (
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={onMoveUp}
              disabled={index === 0}
              aria-label={`Move sub-question ${index + 1} up`}
              title="Move up"
              className="inline-flex h-7 w-7 cursor-pointer items-center justify-center rounded-[4px] border border-border-subtle text-ink-secondary transition-colors duration-150 hover:bg-white/[0.07] hover:text-ink disabled:cursor-not-allowed disabled:opacity-35"
            >
              <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={onMoveDown}
              disabled={index === total - 1}
              aria-label={`Move sub-question ${index + 1} down`}
              title="Move down"
              className="inline-flex h-7 w-7 cursor-pointer items-center justify-center rounded-[4px] border border-border-subtle text-ink-secondary transition-colors duration-150 hover:bg-white/[0.07] hover:text-ink disabled:cursor-not-allowed disabled:opacity-35"
            >
              <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={onDelete}
              disabled={!canDelete}
              aria-label={`Delete sub-question ${index + 1}`}
              title={canDelete ? 'Delete sub-question' : 'Minimum sub-questions required'}
              className="inline-flex h-7 w-7 cursor-pointer items-center justify-center rounded-[4px] border border-border-subtle text-ink-muted transition-colors duration-150 hover:border-contradicted-border hover:bg-contradicted-bg hover:text-contradicted disabled:cursor-not-allowed disabled:opacity-35"
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        )}
      </div>

      <div className="space-y-4">
        <div className="space-y-1.5">
          <FieldLabel htmlFor={`sq-question-${subQuestion.id}`}>Sub-question</FieldLabel>
          {readOnly ? (
            <p className="font-serif text-[1.05rem] leading-relaxed text-ink">
              {subQuestion.question}
            </p>
          ) : (
            <Textarea
              id={`sq-question-${subQuestion.id}`}
              rows={2}
              value={subQuestion.question}
              hasError={Boolean(errors?.question)}
              onChange={(event) => onChange({ ...subQuestion, question: event.target.value })}
              className="min-h-16 rounded-[4px] bg-paper/65 text-sm"
            />
          )}
          {errors?.question && <FieldError>{errors.question}</FieldError>}
        </div>

        <div className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <FieldLabel>Search queries</FieldLabel>
            {!readOnly && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => addListItem('search_queries')}
                leftIcon={<Plus className="h-3.5 w-3.5" />}
              >
                Add query
              </Button>
            )}
          </div>

          {readOnly ? (
            <ul className="space-y-1.5">
              {subQuestion.search_queries.map((q, qIdx) => (
                <li
                  key={qIdx}
                  className="rounded-[4px] border border-white/[0.08] bg-paper/50 px-3 py-1.5 font-mono text-xs text-ink-secondary"
                >
                  {q}
                </li>
              ))}
            </ul>
          ) : (
            <div className="space-y-2">
              {subQuestion.search_queries.map((q, qIdx) => (
                <div key={qIdx} className="flex items-center gap-2">
                  <Input
                    value={q}
                    aria-label={`Search query ${qIdx + 1} for sub-question ${index + 1}`}
                    placeholder="Enter search terms…"
                    onChange={(event) => updateListItem('search_queries', qIdx, event.target.value)}
                    className="min-h-9 rounded-[4px] bg-paper/65 font-mono text-xs"
                  />
                  <button
                    type="button"
                    onClick={() => removeListItem('search_queries', qIdx)}
                    aria-label={`Remove search query ${qIdx + 1}`}
                    className="inline-flex h-8 w-8 shrink-0 cursor-pointer items-center justify-center rounded-[4px] text-ink-muted hover:bg-contradicted-bg hover:text-contradicted"
                  >
                    <X className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </div>
              ))}
            </div>
          )}
          {errors?.searchQueries && <FieldError>{errors.searchQueries}</FieldError>}
        </div>

        <div className="border-t border-white/[0.07] pt-3">
          <button
            type="button"
            onClick={() => setShowCriteria((prev) => !prev)}
            aria-expanded={showCriteria}
            className="inline-flex cursor-pointer items-center gap-1.5 text-xs font-medium text-ink-secondary hover:text-ink"
          >
            <ChevronDown
              className={`h-3.5 w-3.5 transition-transform duration-150 ${
                showCriteria ? 'rotate-180' : ''
              }`}
              aria-hidden="true"
            />
            <span>Source types & inclusion / exclusion criteria</span>
          </button>

          <AnimatePresence initial={false}>
            {showCriteria && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: 'auto' }}
                exit={{ opacity: 0, height: 0 }}
                transition={{ duration: 0.2, ease: EASE_OUT }}
                className="overflow-hidden"
              >
                <div className="mt-3 space-y-4 pt-1">
                  <fieldset className="space-y-1.5">
                    <legend className="text-xs font-medium text-ink-secondary">Source types</legend>
                    <div className="flex flex-wrap gap-4 pt-1 text-xs text-ink">
                      <label className="inline-flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={subQuestion.source_types.includes('academic')}
                          disabled={readOnly}
                          onChange={() => toggleSourceType('academic')}
                          className="h-3.5 w-3.5 accent-[#f4f6f9]"
                        />
                        <span>Academic</span>
                      </label>
                      <label className="inline-flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={subQuestion.source_types.includes('web')}
                          disabled={readOnly}
                          onChange={() => toggleSourceType('web')}
                          className="h-3.5 w-3.5 accent-[#f4f6f9]"
                        />
                        <span>Web</span>
                      </label>
                    </div>
                    {errors?.sourceTypes && <FieldError>{errors.sourceTypes}</FieldError>}
                  </fieldset>

                  <div className="grid gap-4 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-medium text-ink-secondary">
                          Inclusion criteria
                        </span>
                        {!readOnly && (
                          <button
                            type="button"
                            onClick={() => addListItem('inclusion_criteria')}
                            className="cursor-pointer text-[11px] font-medium text-ink-secondary hover:text-ink"
                          >
                            + Add
                          </button>
                        )}
                      </div>
                      {subQuestion.inclusion_criteria.length === 0 ? (
                        <p className="text-xs text-ink-muted">None specified.</p>
                      ) : (
                        <div className="space-y-1.5">
                          {subQuestion.inclusion_criteria.map((c, cIdx) =>
                            readOnly ? (
                              <p key={cIdx} className="text-xs text-ink-secondary">
                                • {c}
                              </p>
                            ) : (
                              <div key={cIdx} className="flex items-center gap-1.5">
                                <Input
                                  value={c}
                                  aria-label={`Inclusion criterion ${cIdx + 1}`}
                                  onChange={(event) =>
                                    updateListItem('inclusion_criteria', cIdx, event.target.value)
                                  }
                                  className="min-h-8 rounded-[4px] bg-paper/60 text-xs"
                                />
                                <button
                                  type="button"
                                  onClick={() => removeListItem('inclusion_criteria', cIdx)}
                                  aria-label={`Remove inclusion criterion ${cIdx + 1}`}
                                  className="inline-flex h-7 w-7 shrink-0 cursor-pointer items-center justify-center rounded-[4px] text-ink-muted hover:text-contradicted"
                                >
                                  <X className="h-3 w-3" aria-hidden="true" />
                                </button>
                              </div>
                            ),
                          )}
                        </div>
                      )}
                    </div>

                    <div className="space-y-1.5">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-medium text-ink-secondary">
                          Exclusion criteria
                        </span>
                        {!readOnly && (
                          <button
                            type="button"
                            onClick={() => addListItem('exclusion_criteria')}
                            className="cursor-pointer text-[11px] font-medium text-ink-secondary hover:text-ink"
                          >
                            + Add
                          </button>
                        )}
                      </div>
                      {subQuestion.exclusion_criteria.length === 0 ? (
                        <p className="text-xs text-ink-muted">None specified.</p>
                      ) : (
                        <div className="space-y-1.5">
                          {subQuestion.exclusion_criteria.map((c, cIdx) =>
                            readOnly ? (
                              <p key={cIdx} className="text-xs text-ink-secondary">
                                • {c}
                              </p>
                            ) : (
                              <div key={cIdx} className="flex items-center gap-1.5">
                                <Input
                                  value={c}
                                  aria-label={`Exclusion criterion ${cIdx + 1}`}
                                  onChange={(event) =>
                                    updateListItem('exclusion_criteria', cIdx, event.target.value)
                                  }
                                  className="min-h-8 rounded-[4px] bg-paper/60 text-xs"
                                />
                                <button
                                  type="button"
                                  onClick={() => removeListItem('exclusion_criteria', cIdx)}
                                  aria-label={`Remove exclusion criterion ${cIdx + 1}`}
                                  className="inline-flex h-7 w-7 shrink-0 cursor-pointer items-center justify-center rounded-[4px] text-ink-muted hover:text-contradicted"
                                >
                                  <X className="h-3 w-3" aria-hidden="true" />
                                </button>
                              </div>
                            ),
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </article>
  );
}
