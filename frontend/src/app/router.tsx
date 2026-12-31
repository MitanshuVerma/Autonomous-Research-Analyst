import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { AppShell } from '@/components/layout';
import { ComponentPreviewPage } from '@/pages/ComponentPreviewPage';
import { HomePlaceholderPage } from '@/pages/HomePlaceholderPage';
import { NotFoundPage } from '@/pages/NotFoundPage';
import { SessionRoutePlaceholderPage } from '@/pages/SessionRoutePlaceholderPage';

export function AppRouter() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell />}>
          <Route path="/" element={<HomePlaceholderPage />} />
          <Route path="/design-system" element={<ComponentPreviewPage />} />
          <Route path="/sessions/:sessionId" element={<SessionRoutePlaceholderPage />} />
          <Route
            path="/sessions/:sessionId/plan"
            element={
              <SessionRoutePlaceholderPage activeTab="plan" section="Plan review (Phase 3)" />
            }
          />
          <Route
            path="/sessions/:sessionId/sources"
            element={
              <SessionRoutePlaceholderPage
                activeTab="sources"
                section="Sources & passages (Phases 4–5)"
              />
            }
          />
          <Route
            path="/sessions/:sessionId/claims"
            element={
              <SessionRoutePlaceholderPage
                activeTab="claims"
                section="Claims & verification (Phases 6–7)"
              />
            }
          />
          <Route
            path="/sessions/:sessionId/report"
            element={
              <SessionRoutePlaceholderPage
                activeTab="report"
                section="Report & evidence inspector (Phase 9)"
              />
            }
          />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
