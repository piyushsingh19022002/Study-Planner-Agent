import { apiClient } from '../api/client';
import type { ApprovalActionResponse, ApprovalsListResponse } from '../types';

export const approvalService = {
  listApprovals: async (conversationId?: string): Promise<ApprovalsListResponse> => {
    const query = conversationId ? `?conversation_id=${encodeURIComponent(conversationId)}` : '';
    return apiClient.get<ApprovalsListResponse>(`/api/approvals${query}`);
  },

  approve: async (approvalId: string): Promise<ApprovalActionResponse> => {
    return apiClient.post<ApprovalActionResponse>(`/api/approvals/${approvalId}/approve`);
  },

  reject: async (approvalId: string, reason?: string): Promise<ApprovalActionResponse> => {
    return apiClient.post<ApprovalActionResponse>(`/api/approvals/${approvalId}/reject`, { reason });
  },
};
