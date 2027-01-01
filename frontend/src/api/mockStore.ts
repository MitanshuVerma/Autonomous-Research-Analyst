import type { ClaimDetailResponse, ClaimsResponse } from '@/types/claim';
import type {
  AskFollowUpRequest,
  AskFollowUpResponse,
  ExportMarkdownResult,
} from '@/types/followUp';
import type { ApprovePlanResponse, ResearchPlan, UpdatePlanRequest } from '@/types/plan';
import type { ResearchReportResponse } from '@/types/report';
import type { CreateSessionRequest, ResearchSession } from '@/types/session';
import type { SourcesResponse } from '@/types/source';
import { ApiError } from './client';

const MOCK_SESSIONS_STORAGE_KEY = 'veritas.mock.sessions.v1';
const MOCK_PLANS_STORAGE_KEY = 'veritas.mock.plans.v1';

function readRecord<T>(key: string): Record<string, T> {
  try {
    const raw = window.localStorage.getItem(key);
    if (!raw) return {};
    return JSON.parse(raw) as Record<string, T>;
  } catch {
    return {};
  }
}

function writeRecord<T>(key: string, value: Record<string, T>): void {
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Ignore storage quota issues in mock mode.
  }
}

function buildDefaultMockPlan(session: ResearchSession): ResearchPlan {
  const now = new Date().toISOString();
  return {
    id: `plan-${session.id}`,
    session_id: session.id,
    version: 1,
    approved_at: null,
    created_at: now,
    updated_at: now,
    plan_json: {
      research_question: session.research_question,
      scope_assumptions: [
        'Focus on empirical evaluations and technical comparisons where available.',
        'Clearly distinguish peer-reviewed papers from preprints and web sources.',
      ],
      date_from: session.scope_config.date_from,
      date_to: session.scope_config.date_to,
      sub_questions: [
        {
          id: 'sq_01',
          question:
            'What types of knowledge update frequency and freshness requirements favor RAG over fine-tuning?',
          search_queries: [
            'RAG vs fine-tuning dynamic knowledge update evaluation',
            'retrieval augmented generation enterprise QA freshness',
          ],
          source_types: session.scope_config.source_types,
          inclusion_criteria: ['Empirical benchmark or technical architecture evaluation'],
          exclusion_criteria: ['Purely promotional vendor blogs without methodology'],
          display_order: 0,
        },
        {
          id: 'sq_02',
          question:
            'How do hallucination rates, citation traceability, and grounding compare between RAG and fine-tuning?',
          search_queries: [
            'RAG hallucination reduction groundedness comparison fine-tuning',
            'source attribution enterprise LLM QA evaluation',
          ],
          source_types: session.scope_config.source_types,
          inclusion_criteria: ['Reports measurable grounding or factuality metrics'],
          exclusion_criteria: ['Unrelated creative writing tasks'],
          display_order: 1,
        },
        {
          id: 'sq_03',
          question:
            'What latency, infrastructure, and total cost trade-offs distinguish RAG from fine-tuning in production?',
          search_queries: [
            'RAG vs fine-tuning inference cost latency enterprise',
            'LLM adaptation deployment trade-offs empirical study',
          ],
          source_types: session.scope_config.source_types,
          inclusion_criteria: ['Includes operational, training, or serving cost discussion'],
          exclusion_criteria: ['Outdated pre-transformer approaches'],
          display_order: 2,
        },
      ],
    },
  };
}

export async function mockCreateSession(payload: CreateSessionRequest): Promise<ResearchSession> {
  const now = new Date().toISOString();
  const id =
    typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
      ? crypto.randomUUID()
      : `mock-${Date.now()}`;

  const session: ResearchSession = {
    id,
    research_question: payload.research_question,
    status: 'awaiting_approval',
    scope_config: payload.scope,
    current_stage: 'plan_ready_mock',
    error_summary: null,
    created_at: now,
    updated_at: now,
    completed_at: null,
  };

  const sessions = readRecord<ResearchSession>(MOCK_SESSIONS_STORAGE_KEY);
  sessions[id] = session;
  writeRecord(MOCK_SESSIONS_STORAGE_KEY, sessions);

  const plans = readRecord<ResearchPlan>(MOCK_PLANS_STORAGE_KEY);
  plans[id] = buildDefaultMockPlan(session);
  writeRecord(MOCK_PLANS_STORAGE_KEY, plans);

  return session;
}

export async function mockGetSession(sessionId: string): Promise<ResearchSession> {
  const sessions = readRecord<ResearchSession>(MOCK_SESSIONS_STORAGE_KEY);
  const existing = sessions[sessionId];
  if (!existing) {
    throw new ApiError({
      status: 404,
      code: 'SESSION_NOT_FOUND',
      message: `Mock session "${sessionId}" was not found.`,
      userMessage: 'No research session was found for this ID.',
    });
  }
  return existing;
}

export async function mockCancelSession(sessionId: string): Promise<ResearchSession> {
  const sessions = readRecord<ResearchSession>(MOCK_SESSIONS_STORAGE_KEY);
  const existing = sessions[sessionId];
  if (!existing) {
    throw new ApiError({
      status: 404,
      code: 'SESSION_NOT_FOUND',
      message: `Mock session "${sessionId}" was not found.`,
      userMessage: 'No research session was found for this ID.',
    });
  }
  if (
    existing.status === 'completed' ||
    existing.status === 'failed' ||
    existing.status === 'cancelled'
  ) {
    throw new ApiError({
      status: 409,
      code: 'SESSION_NOT_CANCELLABLE',
      message: `Cannot cancel session in "${existing.status}" state.`,
    });
  }
  const updated: ResearchSession = {
    ...existing,
    status: 'cancelled',
    current_stage: 'cancelled',
    updated_at: new Date().toISOString(),
  };
  sessions[sessionId] = updated;
  writeRecord(MOCK_SESSIONS_STORAGE_KEY, sessions);
  return updated;
}

export async function mockGetPlan(sessionId: string): Promise<ResearchPlan> {
  const plans = readRecord<ResearchPlan>(MOCK_PLANS_STORAGE_KEY);
  const existing = plans[sessionId];
  if (existing) return existing;

  const session = await mockGetSession(sessionId);
  const created = buildDefaultMockPlan(session);
  plans[sessionId] = created;
  writeRecord(MOCK_PLANS_STORAGE_KEY, plans);
  return created;
}

export async function mockUpdatePlan(
  sessionId: string,
  payload: UpdatePlanRequest,
): Promise<ResearchPlan> {
  const existing = await mockGetPlan(sessionId);
  if (existing.approved_at) {
    throw new ApiError({
      status: 409,
      code: 'PLAN_ALREADY_APPROVED',
      message: 'Approved plans cannot be edited.',
    });
  }
  const updated: ResearchPlan = {
    ...existing,
    version: existing.version + 1,
    plan_json: payload.plan_json,
    updated_at: new Date().toISOString(),
  };
  const plans = readRecord<ResearchPlan>(MOCK_PLANS_STORAGE_KEY);
  plans[sessionId] = updated;
  writeRecord(MOCK_PLANS_STORAGE_KEY, plans);
  return updated;
}

export async function mockApprovePlan(sessionId: string): Promise<ApprovePlanResponse> {
  const existing = await mockGetPlan(sessionId);
  if (existing.approved_at) {
    return { plan: existing, session_status: 'searching' };
  }
  const now = new Date().toISOString();
  const approvedPlan: ResearchPlan = {
    ...existing,
    approved_at: now,
    updated_at: now,
  };
  const plans = readRecord<ResearchPlan>(MOCK_PLANS_STORAGE_KEY);
  plans[sessionId] = approvedPlan;
  writeRecord(MOCK_PLANS_STORAGE_KEY, plans);

  const sessions = readRecord<ResearchSession>(MOCK_SESSIONS_STORAGE_KEY);
  const session = sessions[sessionId];
  if (session) {
    sessions[sessionId] = {
      ...session,
      status: 'searching',
      current_stage: 'searching_mock',
      updated_at: now,
    };
    writeRecord(MOCK_SESSIONS_STORAGE_KEY, sessions);
  }

  return { plan: approvedPlan, session_status: 'searching' };
}

export async function mockGetSources(sessionId: string): Promise<SourcesResponse> {
  const now = new Date().toISOString();
  return {
    total_count: 3,
    search_runs: [
      {
        id: `sr-${sessionId}-1`,
        sub_question_id: 'sq_01',
        provider: 'arxiv',
        query: 'RAG vs fine-tuning dynamic knowledge update',
        round_number: 0,
        status: 'completed',
        result_count: 2,
        error_code: null,
      },
      {
        id: `sr-${sessionId}-2`,
        sub_question_id: 'sq_02',
        provider: 'semantic_scholar',
        query: 'RAG hallucination grounding evaluation',
        round_number: 0,
        status: 'rate_limited',
        result_count: null,
        error_code: 'RATE_LIMIT',
        error_message: 'Semantic Scholar rate limit reached (mock partial failure example).',
      },
      {
        id: `sr-${sessionId}-3`,
        sub_question_id: 'sq_03',
        provider: 'web',
        query: 'enterprise RAG vs fine-tuning latency cost',
        round_number: 0,
        status: 'completed',
        result_count: 1,
        error_code: null,
      },
      {
        id: `sr-${sessionId}-4`,
        sub_question_id: 'sq_02',
        provider: 'arxiv',
        query: 'RAG hallucination empirical comparison enterprise',
        round_number: 1,
        status: 'completed',
        result_count: 1,
        error_code: null,
      },
      {
        id: `sr-${sessionId}-5`,
        sub_question_id: 'sq_03',
        provider: 'web',
        query: 'audited enterprise RAG TCO production benchmark',
        round_number: 2,
        status: 'completed',
        result_count: 0,
        error_code: null,
      },
    ],
    gap_search_summary: {
      ran: true,
      max_rounds: 2,
      rounds_completed: 2,
      stop_reason: 'no_new_evidence',
      stopped_early: true,
      rounds: [
        {
          round_number: 0,
          queries: [
            'RAG vs fine-tuning dynamic knowledge update',
            'RAG hallucination grounding evaluation',
            'enterprise RAG vs fine-tuning latency cost',
          ],
          note: 'Initial search round run from the approved research plan.',
        },
        {
          round_number: 1,
          triggered_by_gap_ids: [`gap-${sessionId}-1`],
          trigger_reason:
            'Semantic Scholar rate limit left sq_02 with insufficient hallucination comparison evidence.',
          queries: ['RAG hallucination empirical comparison enterprise'],
          new_sources_found: 1,
          new_passages_found: 2,
        },
        {
          round_number: 2,
          triggered_by_gap_ids: [`gap-${sessionId}-2`],
          trigger_reason: 'No accessible full-text production cost or TCO benchmarks for sq_03.',
          queries: ['audited enterprise RAG TCO production benchmark'],
          new_sources_found: 0,
          new_passages_found: 0,
          stopped_early: true,
          stop_reason: 'no_new_evidence',
        },
      ],
      gaps: [
        {
          id: `gap-${sessionId}-1`,
          sub_question_id: 'sq_02',
          description: 'Need comparative hallucination evidence after partial provider rate limit.',
          status: 'partially_resolved',
          trigger_round: 0,
          resolution_note:
            'Follow-up round 1 added one comparative preprint (abstract-only access).',
        },
        {
          id: `gap-${sessionId}-2`,
          sub_question_id: 'sq_03',
          description:
            'Missing audited production TCO and serving-latency benchmarks distinguishing RAG from small fine-tuned models.',
          status: 'unresolved',
          trigger_round: 1,
          resolution_note:
            'Follow-up round 2 returned no useful new evidence; remains open as a study limitation.',
        },
      ],
    },
    sources: [
      {
        id: `src-${sessionId}-1`,
        session_id: sessionId,
        title: 'Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks',
        authors: ['Patrick Lewis', 'Ethan Perez', 'Aleksandra Piktus', 'et al.'],
        abstract:
          'We explore a general-purpose fine-tuning recipe for retrieval-augmented generation (RAG) models that combine pre-trained parametric and non-parametric memory for language generation.',
        publication_date: '2020-05-22',
        venue: 'NeurIPS',
        doi: '10.48550/arXiv.2005.11401',
        arxiv_id: '2005.11401',
        semantic_scholar_id: null,
        canonical_url: 'https://arxiv.org/abs/2005.11401',
        source_type: 'paper',
        access_status: 'full_text_accessible',
        providers: ['arxiv', 'semantic_scholar'],
        sub_question_ids: ['sq_01', 'sq_02'],
        deduplicated_count: 2,
        passage_count: 2,
        passages: [
          {
            id: `psg-${sessionId}-1a`,
            source_id: `src-${sessionId}-1`,
            text: 'RAG models combine pre-trained parametric memory with a non-parametric memory index over Wikipedia, enabling knowledge updates by swapping the document index without retraining the generator.',
            passage_type: 'full_text',
            page_number: 2,
            section_title: 'Section 2: Methods',
            paragraph_index: 3,
            start_offset: 1420,
            end_offset: 1612,
          },
          {
            id: `psg-${sessionId}-1b`,
            source_id: `src-${sessionId}-1`,
            text: 'On open-domain QA benchmarks, RAG generates more specific, diverse, and factual language than a state-of-the-art parametric-only seq2seq baseline.',
            passage_type: 'full_text',
            page_number: 5,
            section_title: 'Section 4: Results',
            paragraph_index: 1,
            start_offset: 4820,
            end_offset: 4968,
          },
        ],
        created_at: now,
      },
      {
        id: `src-${sessionId}-2`,
        session_id: sessionId,
        title: 'Fine-Tuning or Retrieval? Comparing Knowledge Injection in LLMs',
        authors: ['Oded Ovadia', 'Menachem Brief', 'Moshik Mishaeli', 'Oren Elisha'],
        abstract:
          'This study compares unsupervised fine-tuning and retrieval-augmented generation on knowledge-intensive tasks across both existing and newly introduced knowledge.',
        publication_date: '2024-01-08',
        venue: 'arXiv preprint',
        doi: null,
        arxiv_id: '2312.05934',
        semantic_scholar_id: null,
        canonical_url: 'https://arxiv.org/abs/2312.05934',
        source_type: 'preprint',
        access_status: 'abstract_only',
        providers: ['arxiv'],
        sub_question_ids: ['sq_01'],
        deduplicated_count: 1,
        passage_count: 1,
        passages: [
          {
            id: `psg-${sessionId}-2a`,
            source_id: `src-${sessionId}-2`,
            text: 'This study compares unsupervised fine-tuning and retrieval-augmented generation on knowledge-intensive tasks across both existing and newly introduced knowledge.',
            passage_type: 'abstract',
            page_number: null,
            section_title: 'Abstract',
            paragraph_index: 0,
            start_offset: null,
            end_offset: null,
          },
        ],
        created_at: now,
      },
      {
        id: `src-${sessionId}-3`,
        session_id: sessionId,
        title: 'Production Evaluation Notes: Cost & Latency Trade-offs in Enterprise QA',
        authors: [],
        abstract: null,
        publication_date: null,
        venue: 'Technical documentation',
        doi: null,
        arxiv_id: null,
        semantic_scholar_id: null,
        canonical_url: 'https://example.org/enterprise-rag-notes',
        source_type: 'webpage',
        access_status: 'metadata_only',
        providers: ['web'],
        sub_question_ids: ['sq_03'],
        deduplicated_count: 1,
        passage_count: 0,
        passages: [],
        created_at: now,
      },
    ],
  };
}

function buildMockClaims(sessionId: string): ClaimDetailResponse[] {
  const now = new Date().toISOString();
  return [
    {
      id: `clm-${sessionId}-1`,
      session_id: sessionId,
      sub_question_id: 'sq_01',
      sub_question_text:
        'What types of knowledge update frequency and freshness requirements favor RAG over fine-tuning?',
      claim_text:
        'Retrieval-augmented generation allows knowledge updates by refreshing the external index without retraining the base model weights.',
      claim_type: 'finding',
      aggregate_status: 'supported',
      verified: true,
      qualifications: [
        'Applies when external documents are indexed and retrieved at inference time.',
      ],
      limitations: ['Does not address retrieval latency or index maintenance overhead.'],
      verification_rationale:
        'Direct support found in full-text methods section describing non-parametric memory updates.',
      linked_source_count: 2,
      linked_passage_count: 2,
      source_access_statuses: ['full_text_accessible', 'abstract_only'],
      created_at: now,
      evidence: [
        {
          id: `ev-${sessionId}-1a`,
          claim_id: `clm-${sessionId}-1`,
          passage_id: `psg-${sessionId}-1a`,
          source_id: `src-${sessionId}-1`,
          relation: 'supports',
          rationale:
            'Explicitly states that knowledge updates can occur by swapping the document index without retraining the generator.',
          evidence_span:
            'enabling knowledge updates by swapping the document index without retraining the generator',
          span_validated: true,
          model_name: 'mock-verifier',
          prompt_version: 'v1',
          passage: {
            id: `psg-${sessionId}-1a`,
            source_id: `src-${sessionId}-1`,
            text: 'RAG models combine pre-trained parametric memory with a non-parametric memory index over Wikipedia, enabling knowledge updates by swapping the document index without retraining the generator.',
            passage_type: 'full_text',
            page_number: 2,
            section_title: 'Section 2: Methods',
            paragraph_index: 3,
            start_offset: 1420,
            end_offset: 1612,
          },
          source: {
            id: `src-${sessionId}-1`,
            title: 'Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks',
            authors: ['Patrick Lewis', 'Ethan Perez', 'Aleksandra Piktus', 'et al.'],
            publication_date: '2020-05-22',
            venue: 'NeurIPS',
            providers: ['arxiv', 'semantic_scholar'],
            canonical_url: 'https://arxiv.org/abs/2005.11401',
            access_status: 'full_text_accessible',
          },
        },
        {
          id: `ev-${sessionId}-1b`,
          claim_id: `clm-${sessionId}-1`,
          passage_id: `psg-${sessionId}-2a`,
          source_id: `src-${sessionId}-2`,
          relation: 'mentions_only',
          rationale:
            'Abstract notes both approaches were compared on newly introduced knowledge but does not detail index replacement mechanics.',
          evidence_span: null,
          span_validated: false,
          model_name: 'mock-verifier',
          prompt_version: 'v1',
          passage: {
            id: `psg-${sessionId}-2a`,
            source_id: `src-${sessionId}-2`,
            text: 'This study compares unsupervised fine-tuning and retrieval-augmented generation on knowledge-intensive tasks across both existing and newly introduced knowledge.',
            passage_type: 'abstract',
            page_number: null,
            section_title: 'Abstract',
            paragraph_index: 0,
            start_offset: null,
            end_offset: null,
          },
          source: {
            id: `src-${sessionId}-2`,
            title: 'Fine-Tuning or Retrieval? Comparing Knowledge Injection in LLMs',
            authors: ['Oded Ovadia', 'Menachem Brief', 'Moshik Mishaeli', 'Oren Elisha'],
            publication_date: '2024-01-08',
            venue: 'arXiv preprint',
            providers: ['arxiv'],
            canonical_url: 'https://arxiv.org/abs/2312.05934',
            access_status: 'abstract_only',
          },
        },
      ],
    },
    {
      id: `clm-${sessionId}-2`,
      session_id: sessionId,
      sub_question_id: 'sq_02',
      sub_question_text:
        'How do hallucination rates, citation traceability, and grounding compare between RAG and fine-tuning?',
      claim_text:
        'RAG universally eliminates hallucinations compared to fine-tuned enterprise models across all domains.',
      claim_type: 'comparison',
      aggregate_status: 'disputed',
      verified: true,
      qualifications: [
        'Overly broad claim; evidence shows reductions in some tasks, not elimination.',
      ],
      limitations: ['Only one full-text source and one abstract-only comparison were checked.'],
      verification_rationale:
        'Collected passages show improved factuality over a baseline, while broader enterprise evaluations still report residual errors.',
      linked_source_count: 2,
      linked_passage_count: 2,
      source_access_statuses: ['full_text_accessible', 'abstract_only'],
      created_at: now,
      evidence: [
        {
          id: `ev-${sessionId}-2a`,
          claim_id: `clm-${sessionId}-2`,
          passage_id: `psg-${sessionId}-1b`,
          source_id: `src-${sessionId}-1`,
          relation: 'supports',
          rationale:
            'Shows RAG generated more factual language than the parametric seq2seq baseline on open-domain QA.',
          evidence_span: 'more specific, diverse, and factual language',
          span_validated: true,
          model_name: 'mock-verifier',
          prompt_version: 'v1',
          passage: {
            id: `psg-${sessionId}-1b`,
            source_id: `src-${sessionId}-1`,
            text: 'On open-domain QA benchmarks, RAG generates more specific, diverse, and factual language than a state-of-the-art parametric-only seq2seq baseline.',
            passage_type: 'full_text',
            page_number: 5,
            section_title: 'Section 4: Results',
            paragraph_index: 1,
            start_offset: 4820,
            end_offset: 4968,
          },
          source: {
            id: `src-${sessionId}-1`,
            title: 'Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks',
            authors: ['Patrick Lewis', 'Ethan Perez', 'Aleksandra Piktus', 'et al.'],
            publication_date: '2020-05-22',
            venue: 'NeurIPS',
            providers: ['arxiv', 'semantic_scholar'],
            canonical_url: 'https://arxiv.org/abs/2005.11401',
            access_status: 'full_text_accessible',
          },
        },
        {
          id: `ev-${sessionId}-2b`,
          claim_id: `clm-${sessionId}-2`,
          passage_id: `psg-${sessionId}-2b`,
          source_id: `src-${sessionId}-2`,
          relation: 'contradicts',
          rationale:
            'Notes that retrieval systems still depend on retrieval accuracy and do not eliminate hallucination across all task types.',
          evidence_span: 'still exhibit errors when retrieved passages are incomplete',
          span_validated: true,
          model_name: 'mock-verifier',
          prompt_version: 'v1',
          passage: {
            id: `psg-${sessionId}-2b`,
            source_id: `src-${sessionId}-2`,
            text: 'While retrieval improves factual recall on newly introduced facts, systems still exhibit errors when retrieved passages are incomplete or ambiguously ranked.',
            passage_type: 'abstract',
            page_number: null,
            section_title: 'Abstract',
            paragraph_index: 1,
            start_offset: null,
            end_offset: null,
          },
          source: {
            id: `src-${sessionId}-2`,
            title: 'Fine-Tuning or Retrieval? Comparing Knowledge Injection in LLMs',
            authors: ['Oded Ovadia', 'Menachem Brief', 'Moshik Mishaeli', 'Oren Elisha'],
            publication_date: '2024-01-08',
            venue: 'arXiv preprint',
            providers: ['arxiv'],
            canonical_url: 'https://arxiv.org/abs/2312.05934',
            access_status: 'abstract_only',
          },
        },
      ],
    },
    {
      id: `clm-${sessionId}-3`,
      session_id: sessionId,
      sub_question_id: 'sq_03',
      sub_question_text:
        'What latency, infrastructure, and total cost trade-offs distinguish RAG from fine-tuning in production?',
      claim_text:
        'Vector index maintenance and reranking can dominate end-to-end serving latency for small fine-tuned models.',
      claim_type: 'limitation',
      aggregate_status: 'needs_review',
      verified: false,
      qualifications: ['Pending full-text cost benchmark extraction.'],
      limitations: ['Only metadata-level web source was collected for this sub-question.'],
      verification_rationale: null,
      linked_source_count: 1,
      linked_passage_count: 0,
      source_access_statuses: ['metadata_only'],
      created_at: now,
      evidence: [],
    },
    {
      id: `clm-${sessionId}-4`,
      session_id: sessionId,
      sub_question_id: 'sq_02',
      sub_question_text:
        'How do hallucination rates, citation traceability, and grounding compare between RAG and fine-tuning?',
      claim_text:
        'Fine-tuning guarantees lower infrastructure complexity than RAG in every enterprise deployment.',
      claim_type: 'comparison',
      aggregate_status: 'contradicted',
      verified: true,
      qualifications: ['Ignores continuous retraining pipelines and GPU hosting costs.'],
      limitations: ['Checked against abstract-level comparative analysis only.'],
      verification_rationale:
        'Collected comparison notes repeated retraining and data-curation overhead for updating parametric weights.',
      linked_source_count: 1,
      linked_passage_count: 1,
      source_access_statuses: ['abstract_only'],
      created_at: now,
      evidence: [
        {
          id: `ev-${sessionId}-4a`,
          claim_id: `clm-${sessionId}-4`,
          passage_id: `psg-${sessionId}-4a`,
          source_id: `src-${sessionId}-2`,
          relation: 'contradicts',
          rationale:
            'Notes that maintaining fresh knowledge via fine-tuning introduces recurring data-preparation and training costs.',
          evidence_span: 'this quote does not appear in stored passage text',
          span_validated: false,
          model_name: 'mock-verifier',
          prompt_version: 'v1',
          passage: {
            id: `psg-${sessionId}-4a`,
            source_id: `src-${sessionId}-2`,
            text: 'Keeping fine-tuned models current requires recurring dataset curation and retraining cycles, whereas retrieval indexes can be updated incrementally.',
            passage_type: 'abstract',
            page_number: null,
            section_title: 'Abstract',
            paragraph_index: 2,
            start_offset: null,
            end_offset: null,
          },
          source: {
            id: `src-${sessionId}-2`,
            title: 'Fine-Tuning or Retrieval? Comparing Knowledge Injection in LLMs',
            authors: ['Oded Ovadia', 'Menachem Brief', 'Moshik Mishaeli', 'Oren Elisha'],
            publication_date: '2024-01-08',
            venue: 'arXiv preprint',
            providers: ['arxiv'],
            canonical_url: 'https://arxiv.org/abs/2312.05934',
            access_status: 'abstract_only',
          },
        },
      ],
    },
    {
      id: `clm-${sessionId}-5`,
      session_id: sessionId,
      sub_question_id: 'sq_03',
      sub_question_text:
        'What latency, infrastructure, and total cost trade-offs distinguish RAG from fine-tuning in production?',
      claim_text: 'Hybrid RAG reduces annual enterprise LLM operating expenditure by exactly 47%.',
      claim_type: 'finding',
      aggregate_status: 'unsupported',
      verified: true,
      qualifications: ['Specific percentage figure lacks direct backing in collected sources.'],
      limitations: ['Only an unclear snippet was available for this quantitative claim.'],
      verification_rationale:
        'No collected passage reports a 47% cost reduction figure; the related passage is ambiguous.',
      linked_source_count: 1,
      linked_passage_count: 1,
      source_access_statuses: ['abstract_only'],
      created_at: now,
      evidence: [
        {
          id: `ev-${sessionId}-5a`,
          claim_id: `clm-${sessionId}-5`,
          passage_id: `psg-${sessionId}-5a`,
          source_id: `src-${sessionId}-2`,
          relation: 'unclear',
          rationale:
            'Discusses cost trade-offs qualitatively without reporting a percentage reduction.',
          evidence_span: null,
          span_validated: false,
          model_name: 'mock-verifier',
          prompt_version: 'v1',
          passage: {
            id: `psg-${sessionId}-5a`,
            source_id: `src-${sessionId}-2`,
            text: 'Cost trade-offs depend heavily on query volume, document churn, and serving architecture.',
            passage_type: 'snippet',
            page_number: null,
            section_title: null,
            paragraph_index: null,
            start_offset: null,
            end_offset: null,
          },
          source: {
            id: `src-${sessionId}-2`,
            title: 'Fine-Tuning or Retrieval? Comparing Knowledge Injection in LLMs',
            authors: ['Oded Ovadia', 'Menachem Brief', 'Moshik Mishaeli', 'Oren Elisha'],
            publication_date: '2024-01-08',
            venue: 'arXiv preprint',
            providers: ['arxiv'],
            canonical_url: 'https://arxiv.org/abs/2312.05934',
            access_status: 'abstract_only',
          },
        },
      ],
    },
  ];
}

export async function mockGetClaims(sessionId: string): Promise<ClaimsResponse> {
  const details = buildMockClaims(sessionId);
  return {
    total_count: details.length,
    claims: details.map(({ evidence: _evidence, ...rest }) => rest),
  };
}

export async function mockGetClaimDetail(claimId: string): Promise<ClaimDetailResponse> {
  const sessionMatch = claimId.match(/^clm-(.+)-\d+$/);
  const sessionId = sessionMatch?.[1] ?? 'demo';
  const details = buildMockClaims(sessionId);
  const found = details.find((c) => c.id === claimId);
  if (!found) {
    throw new ApiError({
      status: 404,
      code: 'CLAIM_NOT_FOUND',
      message: `Mock claim "${claimId}" was not found.`,
      userMessage: 'No claim record was found for this ID.',
    });
  }
  return found;
}

export async function mockGetReport(sessionId: string): Promise<ResearchReportResponse> {
  const now = new Date().toISOString();
  return {
    id: `rpt-${sessionId}-1`,
    session_id: sessionId,
    title: 'RAG vs. Fine-Tuning for Enterprise Question Answering',
    research_question:
      'When is retrieval-augmented generation (RAG) preferable to fine-tuning for enterprise question answering, and what trade-offs should a team consider?',
    version: 1,
    generated_at: now,
    model_name: 'mock-writer',
    prompt_version: 'v1',
    sections: [
      {
        id: 'sec-exec',
        kind: 'executive_summary',
        title: 'Executive summary',
        blocks: [
          {
            id: 'blk-exec-1',
            block_type: 'paragraph',
            text: 'Based on the bounded set of collected passages, retrieval-augmented generation (RAG) is strongest when enterprise knowledge changes frequently and answers must remain traceable to external documents. Fine-tuning remains relevant when shaping response style or task behavior, though claims of universal elimination of hallucinations or lower infrastructure complexity are disputed or contradicted by the collected sources.',
          },
        ],
      },
      {
        id: 'sec-scope',
        kind: 'scope_method',
        title: 'Scope & verification method',
        blocks: [
          {
            id: 'blk-scope-1',
            block_type: 'paragraph',
            text: 'Sources were collected across academic (arXiv, Semantic Scholar) and web providers within the configured round budget (initial round 0 plus up to 2 bounded follow-up gap rounds). Semantic Scholar returned a partial rate-limit error. Each factual claim below links strictly by stable claim_id to the stored passages checked by the verifier.',
          },
        ],
      },
      {
        id: 'sec-findings',
        kind: 'findings',
        title: 'Key findings',
        blocks: [
          {
            id: 'blk-find-1',
            block_type: 'claim',
            claim_id: `clm-${sessionId}-1`,
            claim_status: 'supported',
            source_ids: [`src-${sessionId}-1`, `src-${sessionId}-2`],
            sub_question_id: 'sq_01',
            text: 'Retrieval-augmented generation allows knowledge updates by refreshing the external index without retraining the base model weights.',
          },
          {
            id: 'blk-find-2',
            block_type: 'claim',
            claim_id: `clm-${sessionId}-4`,
            claim_status: 'contradicted',
            source_ids: [`src-${sessionId}-2`],
            sub_question_id: 'sq_02',
            text: 'Fine-tuning does not guarantee lower infrastructure complexity than RAG; collected evidence notes recurring dataset curation and retraining overhead for keeping fine-tuned weights current.',
          },
          {
            id: 'blk-find-3',
            block_type: 'claim',
            claim_id: `clm-${sessionId}-5`,
            claim_status: 'unsupported',
            source_ids: [`src-${sessionId}-2`],
            sub_question_id: 'sq_03',
            text: 'A claim that hybrid RAG reduces annual enterprise LLM operating expenditure by exactly 47% is unsupported by the collected sources.',
          },
        ],
      },
      {
        id: 'sec-disagree',
        kind: 'agreements_disagreements',
        title: 'Agreements & disagreements',
        blocks: [
          {
            id: 'blk-dis-1',
            block_type: 'claim',
            claim_id: `clm-${sessionId}-2`,
            claim_status: 'disputed',
            source_ids: [`src-${sessionId}-1`, `src-${sessionId}-2`],
            sub_question_id: 'sq_02',
            text: 'Whether RAG eliminates hallucinations across all enterprise domains is disputed: full-text benchmark results show more factual outputs than parametric baselines, while comparative abstract evidence reports residual errors when retrieved passages are incomplete.',
          },
        ],
      },
      {
        id: 'sec-gaps',
        kind: 'gaps_limitations',
        title: 'Evidence gaps & limitations',
        blocks: [
          {
            id: 'blk-gap-1',
            block_type: 'paragraph',
            text: 'One source was accessible only at the abstract level and one web source at the metadata level. Follow-up round 2 stopped early with no useful new evidence for production total-cost benchmarks, so the findings below do not represent complete literature coverage.',
          },
          {
            id: 'blk-gap-2',
            block_type: 'claim',
            claim_id: `clm-${sessionId}-3`,
            claim_status: 'needs_review',
            source_ids: [`src-${sessionId}-3`],
            sub_question_id: 'sq_03',
            text: 'Vector index maintenance and reranking can dominate end-to-end serving latency for small fine-tuned models (pending full-text verification).',
          },
        ],
      },
      {
        id: 'sec-conc',
        kind: 'conclusion',
        title: 'Conclusion',
        blocks: [
          {
            id: 'blk-conc-1',
            block_type: 'paragraph',
            text: 'Teams evaluating RAG versus fine-tuning should prioritize RAG when document freshness and passage-level traceability are critical, while explicitly accounting for retrieval quality, index operations, and unverified cost assumptions.',
          },
        ],
      },
    ],
    references: [
      {
        source_id: `src-${sessionId}-1`,
        citation_key: '[1]',
        title: 'Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks',
        authors: ['Patrick Lewis', 'Ethan Perez', 'Aleksandra Piktus', 'et al.'],
        publication_date: '2020-05-22',
        venue: 'NeurIPS',
        canonical_url: 'https://arxiv.org/abs/2005.11401',
        access_status: 'full_text_accessible',
        providers: ['arxiv', 'semantic_scholar'],
      },
      {
        source_id: `src-${sessionId}-2`,
        citation_key: '[2]',
        title: 'Fine-Tuning or Retrieval? Comparing Knowledge Injection in LLMs',
        authors: ['Oded Ovadia', 'Menachem Brief', 'Moshik Mishaeli', 'Oren Elisha'],
        publication_date: '2024-01-08',
        venue: 'arXiv preprint',
        canonical_url: 'https://arxiv.org/abs/2312.05934',
        access_status: 'abstract_only',
        providers: ['arxiv'],
      },
      {
        source_id: `src-${sessionId}-3`,
        citation_key: '[3]',
        title: 'Production Evaluation Notes: Cost & Latency Trade-offs in Enterprise QA',
        authors: [],
        publication_date: null,
        venue: 'Technical documentation',
        canonical_url: 'https://example.org/enterprise-rag-notes',
        access_status: 'metadata_only',
        providers: ['web'],
      },
    ],
    markdown_fallback:
      '# RAG vs. Fine-Tuning for Enterprise Question Answering\n\nFallback Markdown representation.',
  };
}

export async function mockAskFollowUp(
  sessionId: string,
  payload: AskFollowUpRequest,
): Promise<AskFollowUpResponse> {
  const now = new Date().toISOString();
  const q = payload.question.toLowerCase();

  if (q.includes('revenue') || q.includes('quantum') || q.includes('stock') || q.includes('47%')) {
    return {
      id: `fu-${sessionId}-${Date.now()}`,
      session_id: sessionId,
      question: payload.question,
      answer_blocks: [
        'The collected sources in this session do not contain enough direct evidence to answer this question reliably.',
      ],
      citations: [
        {
          claim_id: `clm-${sessionId}-5`,
          label: '[claim-5]',
          claim_status: 'unsupported',
          relation: 'unclear',
        },
      ],
      insufficient_evidence: true,
      has_contradictory_evidence: false,
      used_new_search: false,
      created_at: now,
    };
  }

  return {
    id: `fu-${sessionId}-${Date.now()}`,
    session_id: sessionId,
    question: payload.question,
    answer_blocks: [
      'Within the stored research set, RAG supports incremental knowledge updates by refreshing the external index without retraining model weights.',
      'However, evidence on eliminating hallucinations and reducing infrastructure complexity is disputed or contradicted across the collected full-text and abstract passages.',
    ],
    citations: [
      {
        claim_id: `clm-${sessionId}-1`,
        label: '[claim-1]',
        claim_status: 'supported',
        relation: 'supports',
        source_title: 'Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks',
      },
      {
        claim_id: `clm-${sessionId}-2`,
        label: '[claim-2]',
        claim_status: 'disputed',
        relation: 'contradicts',
        source_title: 'Fine-Tuning or Retrieval? Comparing Knowledge Injection in LLMs',
      },
    ],
    insufficient_evidence: false,
    has_contradictory_evidence: true,
    used_new_search: false,
    created_at: now,
  };
}

export async function mockExportReportMarkdown(sessionId: string): Promise<ExportMarkdownResult> {
  const report = await mockGetReport(sessionId);
  const lines: string[] = [`# ${report.title}`, '', `> ${report.research_question}`, ''];

  for (const section of report.sections) {
    lines.push(`## ${section.title}`, '');
    for (const block of section.blocks) {
      if (block.block_type === 'claim' && block.claim_id) {
        const status = block.claim_status ? `[${block.claim_status}] ` : '';
        lines.push(`- ${status}${block.text} (\`${block.claim_id}\`)`);
      } else {
        lines.push(block.text);
      }
      lines.push('');
    }
  }

  lines.push('## References', '');
  for (const ref of report.references) {
    const key = ref.citation_key ? `${ref.citation_key} ` : '';
    lines.push(`- ${key}${ref.title} (${ref.access_status})`);
  }

  return {
    filename: `veritas-report-${sessionId}.md`,
    markdown: lines.join('\n'),
  };
}
