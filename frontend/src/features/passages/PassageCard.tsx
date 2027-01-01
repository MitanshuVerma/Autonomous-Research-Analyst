import { AlertTriangle, MapPin } from 'lucide-react';
import { PassageTypeBadge } from '@/components/ui';
import type { SourcePassage } from '@/types/source';

function formatLocator(passage: SourcePassage): string[] {
  const parts: string[] = [];
  if (typeof passage.page_number === 'number') {
    parts.push(`Page ${passage.page_number}`);
  }
  if (passage.section_title) {
    parts.push(passage.section_title);
  }
  if (typeof passage.paragraph_index === 'number') {
    parts.push(`Paragraph ${passage.paragraph_index}`);
  }
  if (typeof passage.start_offset === 'number' && typeof passage.end_offset === 'number') {
    parts.push(`Offsets ${passage.start_offset}–${passage.end_offset}`);
  }
  return parts;
}

/**
 * Displays the exact stored source passage verbatim without paraphrasing.
 * Explicitly flags abstract and snippet passages so readers never mistake them for full text.
 */
export function PassageCard({
  passage,
  highlightedSpan,
}: {
  passage: SourcePassage;
  highlightedSpan?: string | null;
}) {
  const locatorParts = formatLocator(passage);

  const renderExactText = () => {
    const trimmedSpan = highlightedSpan?.trim();
    if (!trimmedSpan) return passage.text;
    const idx = passage.text.indexOf(trimmedSpan);
    if (idx === -1) return passage.text;
    return (
      <>
        {passage.text.slice(0, idx)}
        <mark className="rounded-[2px] bg-[#38bdf8]/20 px-0.5 text-ink">
          {passage.text.slice(idx, idx + trimmedSpan.length)}
        </mark>
        {passage.text.slice(idx + trimmedSpan.length)}
      </>
    );
  };

  return (
    <article className="space-y-3 rounded-[6px] border border-white/[0.1] bg-paper/70 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <PassageTypeBadge type={passage.passage_type} />
        <span className="font-mono text-[11px] text-ink-muted">{passage.id}</span>
      </div>

      {passage.passage_type === 'abstract' && (
        <p className="flex items-start gap-2 rounded-[4px] border border-disputed-border bg-disputed-bg px-3 py-2 text-xs text-disputed">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>Abstract only — full paper text was not inspected for this passage.</span>
        </p>
      )}

      {passage.passage_type === 'snippet' && (
        <p className="flex items-start gap-2 rounded-[4px] border border-review-border bg-review-bg px-3 py-2 text-xs text-review">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>Web or search snippet — surrounding document context may be incomplete.</span>
        </p>
      )}

      <div className="rounded-[4px] border border-white/[0.07] bg-surface/80 p-3.5">
        <p className="text-[11px] font-medium tracking-wide text-ink-muted uppercase">
          Stored passage text (verbatim)
        </p>
        <p className="mt-2 font-serif text-[0.95rem] leading-[1.68] whitespace-pre-wrap text-ink">
          {renderExactText()}
        </p>
      </div>

      <div className="flex items-start gap-2 text-xs text-ink-secondary">
        <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ink-muted" aria-hidden="true" />
        {locatorParts.length > 0 ? (
          <span className="tabular-nums">{locatorParts.join(' · ')}</span>
        ) : (
          <span className="text-ink-muted">Locator unavailable</span>
        )}
      </div>
    </article>
  );
}
