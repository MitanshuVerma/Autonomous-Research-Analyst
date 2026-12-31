import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { HomePlaceholderPage } from '@/pages/HomePlaceholderPage';
import { SessionRoutePlaceholderPage } from '@/pages/SessionRoutePlaceholderPage';
import { NotFoundPage } from '@/pages/NotFoundPage';

export function AppRouter() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<HomePlaceholderPage />} />
        <Route path="/sessions/:sessionId" element={<SessionRoutePlaceholderPage />} />
        <Route
          path="/sessions/:sessionId/plan"
          element={<SessionRoutePlaceholderPage section="Plan Review (Phase 3)" />}
        />
        <Route
          path="/sessions/:sessionId/sources"
          element={<SessionRoutePlaceholderPage section="Sources & Passages (Phases 4–5)" />}
        />
        <Route
          path="/sessions/:sessionId/claims"
          element={<SessionRoutePlaceholderPage section="Claims & Verification (Phases 6–7)" />}
        />
        <Route
          path="/sessions/:sessionId/report"
          element={<SessionRoutePlaceholderPage section="Report & Evidence Inspector (Phase 9)" />}
        />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </BrowserRouter>
  );
}
