/**
 * store/authStore.ts — Authentication state management with Zustand.
 *
 * Persists token in localStorage for session restoration on page reload.
 * The store is the single source of truth for auth state in the frontend.
 */

import { create } from "zustand";
import { authService } from "../services/auth";
import type { LoginRequest, RegisterRequest, User } from "../types/user";
import type { UserRole } from "../types/enums";

const TOKEN_KEY = "exam_platform_token";

interface AuthState {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  error: string | null;

  login: (data: LoginRequest) => Promise<void>;
  register: (data: RegisterRequest) => Promise<void>;
  logout: () => Promise<void>;
  checkSession: () => Promise<void>;
  clearError: () => void;
  hasRole: (roles: UserRole[]) => boolean;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  user: null,
  token: localStorage.getItem(TOKEN_KEY),
  isAuthenticated: !!localStorage.getItem(TOKEN_KEY),
  isLoading: false,
  error: null,

  login: async (data: LoginRequest) => {
    set({ isLoading: true, error: null });
    try {
      const response = await authService.login(data);
      localStorage.setItem(TOKEN_KEY, response.token);
      const user = await authService.getMe();
      set({
        token: response.token,
        user,
        isAuthenticated: true,
        isLoading: false,
      });
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "Login failed";
      set({ isLoading: false, error: message, isAuthenticated: false });
      throw err;
    }
  },

  register: async (data: RegisterRequest) => {
    set({ isLoading: true, error: null });
    try {
      const response = await authService.register(data);
      localStorage.setItem(TOKEN_KEY, response.token);
      const user = await authService.getMe();
      set({
        token: response.token,
        user,
        isAuthenticated: true,
        isLoading: false,
      });
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "Registration failed";
      set({ isLoading: false, error: message });
      throw err;
    }
  },

  logout: async () => {
    set({ isLoading: true });
    try {
      await authService.logout();
    } catch {
      /* ignore logout errors — clear local state anyway */
    } finally {
      localStorage.removeItem(TOKEN_KEY);
      set({ token: null, user: null, isAuthenticated: false, isLoading: false });
    }
  },

  checkSession: async () => {
    const token = localStorage.getItem(TOKEN_KEY);
    if (!token) {
      set({ isAuthenticated: false, user: null });
      return;
    }
    set({ isLoading: true });
    try {
      const user = await authService.getMe();
      set({ user, isAuthenticated: true, isLoading: false, token });
    } catch (err: unknown) {
      // Only clear token on actual 401 (invalid/expired session)
      // Network errors and 500s should NOT log the user out
      const isAuthError =
        err instanceof Error &&
        (err.message.includes("401") || err.message.includes("Authentication"));
      if (isAuthError) {
        localStorage.removeItem(TOKEN_KEY);
        set({ token: null, user: null, isAuthenticated: false, isLoading: false });
      } else {
        // Keep the token, assume authenticated based on localStorage
        set({ isAuthenticated: true, isLoading: false, token });
      }
    }
  },

  clearError: () => set({ error: null }),

  hasRole: (roles: UserRole[]) => {
    const { user } = get();
    if (!user) return false;
    return roles.includes(user.role as UserRole);
  },
}));
