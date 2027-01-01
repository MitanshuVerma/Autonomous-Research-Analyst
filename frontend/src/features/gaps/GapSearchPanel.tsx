import { AlertTriangle, CheckCircle2, CircleDashed, Info, Search, StopCircle } from 'lucide-react';
import { Badge } from '@/components/ui';
import type { EvidenceGapItem, GapSearchRound, GapSearchSummary, GapStopReason } from '@/types/gap';
import type { SearchRunRecord } from '@/types/source';

const STOP_REASON_LABELS: Record<GapStopReason, string> = {
  no_gaps_detected: 'No follow-up needed — no material evidence gaps were flagged',
  all_gaps_resolved: 'Stopped after flagged gaps gained supporting or contradicting passages',
  no_new_evidence: 'Stopped early — no useful new sources or passages were found',
  round_limit_reached: 'Stopped at the configured follow-up round limit',
  provider_unavailable: 'Stopped early because search providers were unavailable',
  cancelled: 'Stopped because the session was cancelled',
};

function gapStatusBadge(status: EvidenceGapItem['status']) {
  if (status === 'resolved') {
    return (
      <Badge tone="supported" icon={<CheckCircle2 className="h-3 w-3" />}>
        Resolved
      </Badge>
    );
  }
  if (status === 'partially_resolved') {
    return (
      <Badge tone="disputed" icon={<AlertTriangle className="h-3 w-3" />}>
        Partially resolved
      </Badge>
    );
  }
  return (
    <Badge tone="contradicted" icon={<AlertTriangle className="h-3 w-3" />}>
      Unresolved
    </Badge>
  );
}

/**
 * Derives a minimal, honest gap-search summary purely from persisted search runs
 * when the backend has not returned an explicit `gap_search_summary` payload.
 * Never fabricates gap descriptions or passage counts.
 */
function deriveSummaryFromRuns(
  runs: SearchRunRecord[],
  maxRounds: number,
): GapSearchSummary | null {
  if (runs.length === 0) return null;

  const roundNumbers = Array.from(new Set(runs.map((r) => r.round_number))).sort((a, b) => a - b);
  const followUpRounds = roundNumbers.filter((n) => n > 0);

  const rounds: GapSearchRound[] = roundNumbers.map((roundNumber) => {
    const roundRuns = runs.filter((r) => r.round_number === roundNumber);
    const hasAllCounts = roundRuns.every((r) => typeof r.result_count === 'number');
    const totalResults = hasAllCounts
      ? roundRuns.reduce((sum, r) => sum + (r.result_count ?? 0), 0)
      : null;

    return {
      round_number: roundNumber,
      queries: roundRuns.map((r) => r.query),
      new_sources_found: roundNumber > 0 ? totalResults : null,
      new_passages_found: null,
      stopped_early: false,
      note:
        roundNumber === 0
          ? 'Initial search round executed from the approved research plan.'
          : 'Follow-up search round recorded in search history. Detailed gap description unavailable from API.',
    };
  });

  return {
    ran: followUpRounds.length > 0,
    max_rounds: maxRounds,
    rounds_completed: followUpRounds.length,
    stop_reason: followUpRounds.length === 0 ? 'no_gaps_detected' : null,
    stopped_early: false,
    rounds,
    gaps: [],
  };
}

function formatRoundHeading(roundNumber: number): string {
  if (roundNumber === 0) return 'Round 0 · Initial search';
  return `Round ${roundNumber} · Follow-up gap search`;
}

/**
 * Displays bounded evidence-gap follow-up search activity (rounds 0–2),
 * triggering gaps, newly found sources/passages, unresolved gaps, early stops,
 * and explicit coverage limitations. Never implies complete literature coverage.
 */
export function GapSearchPanel({
  summary,
  searchRuns = [],
  maxGapSearchRounds = 2,
}: {
  summary?: GapSearchSummary | null;
  searchRuns?: SearchRunRecord[];
  maxGapSearchRounds?: number;
}) {
  const effectiveSummary = summary ?? deriveSummaryFromRuns(searchRuns, maxGapSearchRounds);

  if (!effectiveSummary) {
    return null;
  }

  const maxRounds =
    typeof effectiveSummary.max_rounds === 'number'
      ? effectiveSummary.max_rounds
      : maxGapSearchRounds;
  const unresolvedGaps = effectiveSummary.gaps.filter((g) => g.status === 'unresolved');
  const resolvedOrPartialGaps = effectiveSummary.gaps.filter((g) => g.status !== 'unresolved');
  const followUpRounds = effectiveSummary.rounds.filter((r) => r.round_number > 0);
  const gapById = new Map(effectiveSummary.gaps.map((g) => [g.id, g]));

  return (
    <section
      aria-labelledby="gap-search-heading"
      className="veritas-card-surface rounded-[6px] border border-border-subtle bg-surface/85 backdrop-blur-sm"
    >
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-white/[0.08] px-4 py-3.5 sm:px-5">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 id="gap-search-heading" className="font-serif text-base font-medium text-ink">
              Evidence gaps &amp; follow-up search
            </h3>

            {effectiveSummary.ran ? (
              <Badge tone="review" icon={<Search className="h-3 w-3" />}>
                Gap search ran ({followUpRounds.length}{' '}
                {followUpRounds.length === 1 ? 'round' : 'rounds'})
              </Badge>
            ) : (
              <Badge tone="neutral" icon={<CircleDashed className="h-3 w-3" />}>
                Gap search did not run
              </Badge>
            )}

            {effectiveSummary.stopped_early && (
              <Badge tone="disputed" icon={<StopCircle className="h-3 w-3" />}>
                Stopped early
              </Badge>
            )}

            {unresolvedGaps.length > 0 && (
              <Badge tone="contradicted" icon={<AlertTriangle className="h-3 w-3" />}>
                {unresolvedGaps.length} unresolved {unresolvedGaps.length === 1 ? 'gap' : 'gaps'}
              </Badge>
            )}
          </div>

          <p className="text-xs text-ink-muted tabular-nums">
            Configured limit: up to {maxRounds} follow-up {maxRounds === 1 ? 'round' : 'rounds'}{' '}
            after initial round 0
          </p>
        </div>
      </div>

      <div className="space-y-4 px-4 py-4 sm:px-5">
        {effectiveSummary.stop_reason && (
          <p className="flex items-start gap-2 rounded-[4px] border border-white/[0.08] bg-paper/60 px-3 py-2 text-xs leading-relaxed text-ink-secondary">
            {effectiveSummary.stopped_early ? (
              <StopCircle
                className="mt-0.5 h-3.5 w-3.5 shrink-0 text-disputed"
                aria-hidden="true"
              />
            ) : (
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ink-muted" aria-hidden="true" />
            )}
            <span>{STOP_REASON_LABELS[effectiveSummary.stop_reason]}</span>
          </p>
        )}

        {effectiveSummary.rounds.length > 0 && (
          <ol className="space-y-3" aria-label="Search rounds">
            {effectiveSummary.rounds.map((round) => {
              const triggerGaps = (round.triggered_by_gap_ids ?? [])
                .map((id) => gapById.get(id))
                .filter((g): g is EvidenceGapItem => Boolean(g));

              return (
                <li
                  key={round.round_number}
                  className="space-y-2 rounded-[6px] border border-white/[0.08] bg-paper/65 p-3.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-medium text-ink tabular-nums">
                        {formatRoundHeading(round.round_number)}
                      </span>
                      {round.stopped_early && (
                        <Badge tone="disputed" icon={<StopCircle className="h-3 w-3" />}>
                          Early stop
                        </Badge>
                      )}
                    </div>

                    {round.round_number > 0 &&
                      (typeof round.new_sources_found === 'number' ||
                        typeof round.new_passages_found === 'number') && (
                        <div className="flex flex-wrap items-center gap-3 font-mono text-[11px] text-ink-secondary tabular-nums">
                          {typeof round.new_sources_found === 'number' && (
                            <span>
                              {round.new_sources_found} new{' '}
                              {round.new_sources_found === 1 ? 'source' : 'sources'}
                            </span>
                          )}
                          {typeof round.new_passages_found === 'number' && (
                            <span>
                              {round.new_passages_found} new{' '}
                              {round.new_passages_found === 1 ? 'passage' : 'passages'}
                            </span>
                          )}
                        </div>
                      )}
                  </div>

                  {round.trigger_reason && (
                    <p className="text-xs leading-relaxed text-ink-secondary">
                      <span className="font-medium text-ink">Triggered by: </span>
                      {round.trigger_reason}
                    </p>
                  )}

                  {triggerGaps.length > 0 && (
                    <ul className="space-y-1 pl-4 text-xs text-ink-secondary list-disc">
                      {triggerGaps.map((gap) => (
                        <li key={gap.id}>
                          {gap.sub_question_id && (
                            <span className="mr-1.5 font-mono text-[11px] text-ink-muted">
                              {gap.sub_question_id}
                            </span>
                          )}
                          <span>{gap.description}</span>
                        </li>
                      ))}
                    </ul>
                  )}

                  {round.note && <p className="text-xs text-ink-muted">{round.note}</p>}

                  {round.queries && round.queries.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-0.5">
                      {round.queries.map((query, idx) => (
                        <span
                          key={`${round.round_number}-${idx}`}
                          className="rounded-[3px] border border-white/[0.08] bg-surface/70 px-2 py-0.5 font-mono text-[11px] text-ink-muted"
                        >
                          {query}
                        </span>
                      ))}
                    </div>
                  )}

                  {round.stop_reason === 'no_new_evidence' && (
                    <p className="text-xs text-disputed">
                      No useful new evidence was returned in this round, so follow-up search stopped
                      early.
                    </p>
                  )}
                </li>
              );
            })}
          </ol>
        )}

        {unresolvedGaps.length > 0 && (
          <div className="space-y-2.5 rounded-[6px] border border-contradicted-border bg-contradicted-bg/45 p-3.5">
            <p className="flex items-center gap-1.5 text-xs font-medium text-contradicted">
              <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>Unresolved evidence gaps</span>
            </p>
            <ul className="space-y-2.5">
              {unresolvedGaps.map((gap) => (
                <li key={gap.id} className="space-y-1 text-xs">
                  <div className="flex flex-wrap items-center gap-2">
                    {gapStatusBadge(gap.status)}
                    {gap.sub_question_id && (
                      <span className="font-mono text-[11px] text-ink-muted">
                        {gap.sub_question_id}
                      </span>
                    )}
                    <span className="text-ink-muted tabular-nums">
                      Flagged after round {gap.trigger_round}
                    </span>
                  </div>
                  <p className="leading-relaxed text-ink">{gap.description}</p>
                  {gap.resolution_note && (
                    <p className="text-ink-secondary">{gap.resolution_note}</p>
                  )}
                </li>
              ))}
            </ul>
          </div>
        )}

        {resolvedOrPartialGaps.length > 0 && (
          <div className="space-y-2 rounded-[6px] border border-white/[0.08] bg-paper/50 p-3.5">
            <p className="text-xs font-medium text-ink">Addressed gaps</p>
            <ul className="space-y-2">
              {resolvedOrPartialGaps.map((gap) => (
                <li key={gap.id} className="space-y-1 text-xs">
                  <div className="flex flex-wrap items-center gap-2">
                    {gapStatusBadge(gap.status)}
                    {gap.sub_question_id && (
                      <span className="font-mono text-[11px] text-ink-muted">
                        {gap.sub_question_id}
                      </span>
                    )}
                  </div>
                  <p className="text-ink-secondary">{gap.description}</p>
                  {gap.resolution_note && <p className="text-ink-muted">{gap.resolution_note}</p>}
                </li>
              ))}
            </ul>
          </div>
        )}

        <p className="border-t border-white/[0.07] pt-3 text-[11px] leading-relaxed text-ink-muted">
          Bounded research scope: gap search is capped at {maxRounds} follow-up{' '}
          {maxRounds === 1 ? 'round' : 'rounds'} and checks only retrieved sources. It does not
          imply unlimited research or complete literature coverage.
        </p>
      </div>
    </section>
  );
}
