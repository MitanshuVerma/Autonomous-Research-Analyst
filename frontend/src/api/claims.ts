import type { ClaimDetailResponse, ClaimsResponse } from '@/types/claim';
import { apiRequest } from './client';
import { isMockApiEnabled } from './config';
import { mockGetClaimDetail, mockGetClaims } from './mockStore';

export async function getClaims(sessionId: string, signal?: AbortSignal): Promise<ClaimsResponse> {
  if (isMockApiEnabled()) {
    return mockGetClaims(sessionId);
  }

  return apiRequest<ClaimsResponse>(`/api/v1/sessions/${encodeURIComponent(sessionId)}/claims`, {
    method: 'GET',
    signal,
  });
}

export async function getClaimDetail(
  claimId: string,
  signal?: AbortSignal,
): Promise<ClaimDetailResponse> {
  if (isMockApiEnabled()) {
    return mockGetClaimDetail(claimId);
  }

  return apiRequest<ClaimDetailResponse>(`/api/v1/claims/${encodeURIComponent(claimId)}`, {
    method: 'GET',
    signal,
  });
}
