import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { AppShell } from '@/components/layout';
import { ResearchHomePage } from '@/features/research-home';
import { SessionPage } from '@/features/session';
import { ComponentPreviewPage } from '@/pages/ComponentPreviewPage';
import { NotFoundPage } from '@/pages/NotFoundPage';

export function AppRouter() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell />}>
          <Route path="/" element={<ResearchHomePage />} />
          <Route path="/design-system" element={<ComponentPreviewPage />} />
          <Route path="/sessions/:sessionId" element={<SessionPage activeTab="overview" />} />
          <Route
            path="/sessions/:sessionId/plan"
            element={<SessionPage activeTab="plan" sectionLabel="Plan review (Phase 3)" />}
          />
          <Route
            path="/sessions/:sessionId/sources"
            element={
              <SessionPage activeTab="sources" sectionLabel="Sources & passages (Phases 4–5)" />
            }
          />
          <Route
            path="/sessions/:sessionId/claims"
            element={
              <SessionPage activeTab="claims" sectionLabel="Claims & verification (Phases 6–7)" />
            }
          />
          <Route
            path="/sessions/:sessionId/report"
            element={
              <SessionPage
                activeTab="report"
                sectionLabel="Report & evidence inspector (Phase 9)"
              />
            }
          />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
