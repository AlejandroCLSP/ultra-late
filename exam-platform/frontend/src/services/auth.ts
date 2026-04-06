/**
 * services/auth.ts — Authentication API service.
 */

import { api } from "./api";
import type { AuthTokenResponse, LoginRequest, RegisterRequest, User } from "../types/user";

export interface SetupRequest {
  username: string;
  email: string;
  password: string;
}

export const authService = {
  register: (data: RegisterRequest): Promise<AuthTokenResponse> =>
    api.post<AuthTokenResponse>("/auth/register", data),

  login: (data: LoginRequest): Promise<AuthTokenResponse> =>
    api.post<AuthTokenResponse>("/auth/login", data),

  logout: (): Promise<{ message: string }> =>
    api.post<{ message: string }>("/auth/logout"),

  getMe: (): Promise<User> => api.get<User>("/auth/me"),

  /** First-run admin setup. Returns 201 on success, throws ApiError with status 409 if admin already exists. */
  setup: (data: SetupRequest): Promise<AuthTokenResponse> =>
    api.post<AuthTokenResponse>("/auth/setup", data),
};
