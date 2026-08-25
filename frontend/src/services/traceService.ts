import { apiClient } from '../api/client';
import type { TraceResponse } from '../types';

export const traceService = {
  getTrace: async (traceId: string): Promise<TraceResponse> => {
    return apiClient.get<TraceResponse>(`/api/traces/${encodeURIComponent(traceId)}`);
  },
};
