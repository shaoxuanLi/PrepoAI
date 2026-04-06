import { AnnotationSubmission, TaskItem } from "../types/domain";
import { mockTasks } from "../mocks/data";

const API_BASE = import.meta.env.VITE_API_BASE ?? "http://localhost:8000/api/v1";

function getAccessToken(): string | null {
  const raw = localStorage.getItem("preproai_tokens");
  if (!raw) return null;
  try {
    return (JSON.parse(raw) as { access_token: string }).access_token;
  } catch {
    return null;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getAccessToken();
  const authHeaders: Record<string, string> = token
    ? { Authorization: `Bearer ${token}` }
    : {};

  const resp = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...authHeaders,
      ...(init?.headers ?? {})
    },
    ...init
  });

  if (!resp.ok) {
    throw new Error(`API ${path} failed: ${resp.status}`);
  }

  return (await resp.json()) as T;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export async function loginUser(username: string, password: string): Promise<LoginResponse> {
  return request<LoginResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ username, password })
  });
}

export async function registerUser(
  username: string,
  email: string,
  password: string,
  organizationId: number
): Promise<{ id: number; username: string; role: string }> {
  return request("/auth/register", {
    method: "POST",
    body: JSON.stringify({ username, email, password, organization_id: organizationId })
  });
}

export async function fetchMe(): Promise<{
  id: number;
  username: string;
  role: string;
  points: number;
  organization_id: number;
}> {
  return request("/auth/me");
}

export async function fetchTaskSquare(): Promise<TaskItem[]> {
  try {
    const tasks = await request<any[]>("/tasks/square");
    return tasks.map((task) => ({
      id: task.id,
      projectId: task.project_id,
      title: `任务 #${task.id}`,
      status: task.status,
      modality: task.modality,
      prompt: "",
      responses: []
    }));
  } catch {
    return mockTasks;
  }
}

export async function claimTask(taskId: number, userId: number): Promise<void> {
  try {
    await request(`/tasks/${taskId}/claim`, {
      method: "POST",
      body: JSON.stringify({ user_id: userId })
    });
  } catch {
    return;
  }
}

export async function submitAnnotation(payload: AnnotationSubmission): Promise<void> {
  try {
    await request(`/tasks/${payload.taskId}/submit`, {
      method: "POST",
      body: JSON.stringify({
        user_id: payload.userId,
        annotation_payload: payload
      })
    });
  } catch {
    return;
  }
}
