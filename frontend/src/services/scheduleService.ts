import { apiClient } from '../api/client';
import type { ScheduleResponse } from '../types';

export const scheduleService = {
  getSchedule: async (date?: string): Promise<ScheduleResponse> => {
    const query = date ? `?date=${encodeURIComponent(date)}` : '';
    return apiClient.get<ScheduleResponse>(`/api/schedule${query}`);
  },
};
