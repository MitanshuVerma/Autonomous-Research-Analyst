import { BookOpen } from 'lucide-react';
import { useState } from 'react';
import { EmptyState, ErrorState } from '@/components/feedback';
import { PageContainer } from '@/components/layout';
import {
  AccessStatusBadge,
  Button,
  ClaimStatusBadge,
  Dialog,
  EvidenceRelationBadge,
  FieldError,
  FieldHint,
  FieldLabel,
  Input,
  PageTitle,
  Prose,
  SectionTitle,
  SessionStatusBadge,
  Skeleton,
  SkeletonText,
  TabPanel,
  Tabs,
  Textarea,
} from '@/components/ui';
import {
  AGGREGATE_CLAIM_STATUSES,
  EVIDENCE_RELATIONS,
  SESSION_STATUSES,
  SOURCE_ACCESS_STATUSES,
} from '@/types/api';

const PREVIEW_TABS = [
  { id: 'badges', label: 'Status badges', count: 5 },
  { id: 'controls', label: 'Buttons & inputs' },
  { id: 'states', label: 'Feedback & loading' },
];

export function ComponentPreviewPage() {
  const [activeTab, setActiveTab] = useState('badges');
  const [dialogOpen, setDialogOpen] = useState(false);

  return (
    <PageContainer className="pt-16 pb-12 lg:pt-12">
      <PageTitle>UI component primitives</PageTitle>
      <Prose className="mt-3">
        Reusable Phase 1 components using the exact backend enum values. Status indicators always
        combine icon, text label, and color so meaning never relies on color alone.
      </Prose>

      <Tabs
        items={PREVIEW_TABS}
        activeId={activeTab}
        onChange={setActiveTab}
        ariaLabel="Component categories"
        className="mt-8"
      />

      <TabPanel active={activeTab === 'badges'} className="space-y-8">
        <section>
          <SectionTitle>Aggregate claim statuses</SectionTitle>
          <div className="mt-3 flex flex-wrap gap-2">
            {AGGREGATE_CLAIM_STATUSES.map((status) => (
              <ClaimStatusBadge key={status} status={status} />
            ))}
          </div>
        </section>

        <section>
          <SectionTitle>Evidence relations</SectionTitle>
          <div className="mt-3 flex flex-wrap gap-2">
            {EVIDENCE_RELATIONS.map((relation) => (
              <EvidenceRelationBadge key={relation} relation={relation} />
            ))}
          </div>
        </section>

        <section>
          <SectionTitle>Source access statuses</SectionTitle>
          <div className="mt-3 flex flex-wrap gap-2">
            {SOURCE_ACCESS_STATUSES.map((status) => (
              <AccessStatusBadge key={status} status={status} />
            ))}
          </div>
        </section>

        <section>
          <SectionTitle>Session statuses</SectionTitle>
          <div className="mt-3 flex flex-wrap gap-2">
            {SESSION_STATUSES.map((status) => (
              <SessionStatusBadge key={status} status={status} />
            ))}
          </div>
        </section>
      </TabPanel>

      <TabPanel active={activeTab === 'controls'} className="space-y-8">
        <section>
          <SectionTitle>Buttons</SectionTitle>
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <Button variant="primary">Approve plan</Button>
            <Button variant="secondary">Save edits</Button>
            <Button variant="ghost">Cancel</Button>
            <Button variant="danger">Discard changes</Button>
            <Button variant="primary" isLoading>
              Submitting
            </Button>
            <Button variant="secondary" onClick={() => setDialogOpen(true)}>
              Open dialog
            </Button>
          </div>
        </section>

        <section className="max-w-lg space-y-4">
          <SectionTitle>Form fields</SectionTitle>
          <div className="space-y-1.5">
            <FieldLabel htmlFor="preview-input">Short query</FieldLabel>
            <Input id="preview-input" placeholder="e.g., RAG vs fine-tuning latency" />
            <FieldHint>Optional keywords used when refining a sub-question.</FieldHint>
          </div>

          <div className="space-y-1.5">
            <FieldLabel htmlFor="preview-textarea">Research question</FieldLabel>
            <Textarea
              id="preview-textarea"
              hasError
              aria-describedby="preview-error"
              defaultValue=""
              placeholder="Enter a focused academic or technical question…"
            />
            <FieldError id="preview-error">Enter a research question before continuing.</FieldError>
          </div>
        </section>
      </TabPanel>

      <TabPanel active={activeTab === 'states'} className="space-y-6">
        <ErrorState
          title="Provider temporarily unavailable"
          message="Semantic Scholar timed out while searching sub-question 2. Other provider results are preserved."
          onRetry={() => undefined}
        />

        <EmptyState
          icon={<BookOpen className="h-5 w-5" />}
          title="No passages extracted yet"
          description="Passages appear after sources are collected and parsed following plan approval."
        />

        <div className="rounded-[6px] border border-border-subtle bg-surface p-5">
          <p className="mb-3 text-sm font-medium text-ink">Loading skeleton</p>
          <Skeleton className="mb-3 h-5 w-1/3" />
          <SkeletonText lines={3} />
        </div>
      </TabPanel>

      <Dialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        title="Confirm action"
        description="Press Escape, click outside, or use the controls below to close this dialog."
        footer={
          <>
            <Button variant="ghost" onClick={() => setDialogOpen(false)}>
              Cancel
            </Button>
            <Button variant="primary" onClick={() => setDialogOpen(false)}>
              Done
            </Button>
          </>
        }
      >
        <Prose>
          This accessible dialog restores keyboard focus to the triggering control when closed and
          prevents background scroll while open.
        </Prose>
      </Dialog>
    </PageContainer>
  );
}
