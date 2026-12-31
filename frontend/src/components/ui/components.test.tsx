import { fireEvent, render, screen } from '@testing-library/react';
import { useState } from 'react';
import { describe, expect, it, vi } from 'vitest';
import {
  AccessStatusBadge,
  Button,
  ClaimStatusBadge,
  Dialog,
  EvidenceRelationBadge,
  SessionStatusBadge,
  Tabs,
} from './index';

describe('Phase 1 UI primitives', () => {
  it('renders exact text labels for domain status badges', () => {
    render(
      <div>
        <ClaimStatusBadge status="supported" />
        <ClaimStatusBadge status="disputed" />
        <EvidenceRelationBadge relation="contradicts" />
        <AccessStatusBadge status="abstract_only" />
        <SessionStatusBadge status="awaiting_approval" />
      </div>,
    );

    expect(screen.getByText('Supported')).toBeInTheDocument();
    expect(screen.getByText('Disputed')).toBeInTheDocument();
    expect(screen.getByText('Contradicts')).toBeInTheDocument();
    expect(screen.getByText('Abstract only')).toBeInTheDocument();
    expect(screen.getByText('Awaiting approval')).toBeInTheDocument();
  });

  it('disables button and sets aria-busy when loading', () => {
    render(<Button isLoading>Saving</Button>);
    const btn = screen.getByRole('button', { name: 'Saving' });
    expect(btn).toBeDisabled();
    expect(btn).toHaveAttribute('aria-busy', 'true');
  });

  it('supports keyboard navigation across tabs', () => {
    function Harness() {
      const [active, setActive] = useState('a');
      return (
        <Tabs
          items={[
            { id: 'a', label: 'Alpha' },
            { id: 'b', label: 'Beta' },
            { id: 'c', label: 'Gamma' },
          ]}
          activeId={active}
          onChange={setActive}
          ariaLabel="Demo tabs"
        />
      );
    }

    render(<Harness />);
    const alpha = screen.getByRole('tab', { name: 'Alpha' });
    alpha.focus();
    fireEvent.keyDown(alpha, { key: 'ArrowRight' });
    expect(screen.getByRole('tab', { name: 'Beta' })).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByRole('tab', { name: 'Beta' })).toHaveFocus();
  });

  it('closes dialog on Escape key press', () => {
    const onClose = vi.fn();
    render(
      <Dialog open onClose={onClose} title="Confirm plan">
        <p>Dialog content</p>
      </Dialog>,
    );

    expect(screen.getByRole('dialog', { name: 'Confirm plan' })).toBeInTheDocument();
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});
