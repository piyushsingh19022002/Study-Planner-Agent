import { apiClient } from '../api/client';
import type { AgentChatRequest, AgentChatResponse, HealthResponse } from '../types';

export const agentService = {
  checkHealth: async (): Promise<HealthResponse> => {
    return apiClient.get<HealthResponse>('/api/health');
  },

  chat: async (req: AgentChatRequest): Promise<AgentChatResponse> => {
    return apiClient.post<AgentChatResponse>('/api/agent/chat', req);
  },
};
