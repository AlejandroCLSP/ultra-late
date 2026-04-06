/**
 * types/user.ts — TypeScript interfaces for User and authentication.
 *
 * Matches app/api/auth.py response schemas.
 */

import type { UserRole } from "./enums";

export interface User {
  id: number;
  username: string;
  email: string;
  role: UserRole;
  is_active: boolean;
}

export interface AuthTokenResponse {
  token: string;
  user_id: number;
  username: string;
  role: UserRole;
}

export interface LoginRequest {
  username: string;
  password: string;
}

export interface RegisterRequest {
  username: string;
  email: string;
  password: string;
}
