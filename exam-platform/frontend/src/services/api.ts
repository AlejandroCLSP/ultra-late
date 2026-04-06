/**
 * services/api.ts — Base API client using fetch.
 *
 * Provides a typed fetch wrapper with:
 * - Automatic JSON serialisation/deserialisation
 * - Bearer token injection from auth store
 * - Error handling with typed ApiError
 */

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string,
    message?: string,
  ) {
    super(message ?? detail);
    this.name = "ApiError";
  }
}

const API_BASE = "/api";

function getToken(): string | null {
  return localStorage.getItem("exam_platform_token");
}

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
  extraHeaders?: Record<string, string>,
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...extraHeaders,
  };

  const token = getToken();
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const json = await response.json();
      detail = json.detail ?? json.message ?? detail;
    } catch {
      /* ignore parse errors */
    }
    console.error(`[API] ${method} ${path} → ${response.status}: ${detail}`);
    throw new ApiError(response.status, detail);
  }

  // Handle 204 No Content
  if (response.status === 204) {
    return undefined as T;
  }

  return response.json() as Promise<T>;
}

/**
 * Returns auth headers for use with raw fetch calls (e.g. file uploads).
 * For JSON API calls, prefer using the `api` object instead.
 */
export function getAuthHeaders(): Record<string, string> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;
  return headers;
}

export { API_BASE };

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body),
  put: <T>(path: string, body?: unknown) => request<T>("PUT", path, body),
  patch: <T>(path: string, body?: unknown) => request<T>("PATCH", path, body),
  delete: <T>(path: string) => request<T>("DELETE", path),
};
