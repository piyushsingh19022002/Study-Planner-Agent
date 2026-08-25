import { apiClient } from '../api/client';
import type { TaskCreateRequest, TaskDetail, TasksListResponse } from '../types';

export const taskService = {
  listTasks: async (): Promise<TasksListResponse> => {
    return apiClient.get<TasksListResponse>('/api/tasks');
  },

  createTask: async (task: TaskCreateRequest): Promise<TaskDetail> => {
    return apiClient.post<TaskDetail>('/api/tasks', task);
  },
};
