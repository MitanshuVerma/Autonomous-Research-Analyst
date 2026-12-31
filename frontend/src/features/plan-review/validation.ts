import {
  MAX_SUB_QUESTIONS,
  MIN_SUB_QUESTIONS,
  type PlanSubQuestion,
  type ResearchPlanPayload,
} from '@/types/plan';

export interface SubQuestionErrors {
  question?: string;
  searchQueries?: string;
  sourceTypes?: string;
}

export interface PlanValidationErrors {
  general?: string;
  subQuestions: Record<string, SubQuestionErrors>;
}

export function validatePlan(plan: ResearchPlanPayload): PlanValidationErrors {
  const result: PlanValidationErrors = { subQuestions: {} };

  if (plan.sub_questions.length < MIN_SUB_QUESTIONS) {
    result.general = `Keep at least ${MIN_SUB_QUESTIONS} sub-questions in the research plan.`;
  } else if (plan.sub_questions.length > MAX_SUB_QUESTIONS) {
    result.general = `Keep at most ${MAX_SUB_QUESTIONS} sub-questions for a focused investigation.`;
  }

  for (const sq of plan.sub_questions) {
    const errors: SubQuestionErrors = {};
    if (sq.question.trim().length < 8) {
      errors.question = 'Write a clear sub-question (at least 8 characters).';
    }
    const nonEmptyQueries = sq.search_queries.map((q) => q.trim()).filter(Boolean);
    if (nonEmptyQueries.length === 0) {
      errors.searchQueries = 'Add at least one search query for this sub-question.';
    }
    if (sq.source_types.length === 0) {
      errors.sourceTypes = 'Select at least one source type.';
    }
    if (errors.question || errors.searchQueries || errors.sourceTypes) {
      result.subQuestions[sq.id] = errors;
    }
  }

  return result;
}

export function hasPlanErrors(errors: PlanValidationErrors): boolean {
  return Boolean(errors.general) || Object.keys(errors.subQuestions).length > 0;
}

export function normalizePlanPayload(plan: ResearchPlanPayload): ResearchPlanPayload {
  return {
    ...plan,
    scope_assumptions: plan.scope_assumptions.map((item) => item.trim()).filter(Boolean),
    sub_questions: plan.sub_questions.map((sq: PlanSubQuestion, index: number) => ({
      ...sq,
      question: sq.question.trim(),
      search_queries: sq.search_queries.map((q) => q.trim()).filter(Boolean),
      inclusion_criteria: sq.inclusion_criteria.map((c) => c.trim()).filter(Boolean),
      exclusion_criteria: sq.exclusion_criteria.map((c) => c.trim()).filter(Boolean),
      display_order: index,
    })),
  };
}
