import { Link } from 'react-router-dom';
import { PageContainer } from '@/components/layout';
import { Button, PageTitle, Prose } from '@/components/ui';

export function NotFoundPage() {
  return (
    <PageContainer size="narrow" className="pt-20 pb-16">
      <PageTitle>Page not found</PageTitle>
      <Prose className="mt-3">
        The requested route does not exist in this research workspace. Check the session ID or
        return to the research home page.
      </Prose>
      <div className="mt-6">
        <Link to="/" className="no-underline">
          <Button variant="primary">Return home</Button>
        </Link>
      </div>
    </PageContainer>
  );
}
