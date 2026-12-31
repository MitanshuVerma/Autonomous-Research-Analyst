import type { ResearchScopeConfig } from '@/types/session';

export const MIN_QUESTION_LENGTH = 10;
export const MAX_QUESTION_LENGTH = 2000;
export const MIN_SOURCES = 5;
export const MAX_SOURCES = 100;
export const MAX_GAP_SEARCH_ROUNDS = 2;

export const DEMO_RESEARCH_QUESTION =
  'When is retrieval-augmented generation (RAG) preferable to fine-tuning for enterprise question answering, and what trade-offs should a team consider?';

export interface ResearchFormErrors {
  question?: string;
  dateRange?: string;
  sourceTypes?: string;
  maxSources?: string;
}

export function validateResearchForm(
  rawQuestion: string,
  scope: ResearchScopeConfig,
): ResearchFormErrors {
  const errors: ResearchFormErrors = {};
  const trimmed = rawQuestion.trim();

  if (trimmed.length === 0) {
    errors.question = 'Enter a research question before creating a session.';
  } else if (trimmed.length < MIN_QUESTION_LENGTH) {
    errors.question = `Write a more specific question (at least ${MIN_QUESTION_LENGTH} characters).`;
  } else if (trimmed.length > MAX_QUESTION_LENGTH) {
    errors.question = `Keep your question under ${MAX_QUESTION_LENGTH.toLocaleString()} characters (currently ${trimmed.length.toLocaleString()}).`;
  }

  if (scope.date_from && scope.date_to && scope.date_from > scope.date_to) {
    errors.dateRange = 'Start date must be on or before the end date.';
  }

  if (scope.source_types.length === 0) {
    errors.sourceTypes = 'Select at least one source type to search.';
  }

  if (
    !Number.isInteger(scope.max_sources) ||
    scope.max_sources < MIN_SOURCES ||
    scope.max_sources > MAX_SOURCES
  ) {
    errors.maxSources = `Choose between ${MIN_SOURCES} and ${MAX_SOURCES} maximum sources.`;
  }

  return errors;
}

export function hasFormErrors(errors: ResearchFormErrors): boolean {
  return Object.keys(errors).length > 0;
}
