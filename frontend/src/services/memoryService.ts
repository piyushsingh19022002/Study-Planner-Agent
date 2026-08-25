import { apiClient } from '../api/client';
import type { MemoryListResponse } from '../types';

export const memoryService = {
  listMemories: async (): Promise<MemoryListResponse> => {
    return apiClient.get<MemoryListResponse>('/api/memory');
  },
};
