/**
 * App.tsx — React Router setup with all phase routes wired.
 *
 * Routes:
 *   /          — Home page (Phase 15)
 *   /catalogue — Catalogue (moved from /)
 *   /catalogue/:id — Resource detail
 *   /questions — Question browser
 *   /login     — Login page
 *   /register  — Register page
 *   /setup     — First-run setup wizard (public, no NavBar)
 *   /favourites — Favourites (auth required)
 *   /collections — Collections (auth required)
 *   /builder   — Paper builder (Teacher+)
 *   /builder/:paperId — Specific paper (Teacher+)
 *   /drafts    — Drafts list (Teacher+)
 *   /heatmap   — Spec coverage heatmap (Teacher+)
 *   /admin     — Admin panel (Administrator only)
 *   /admin/*   — Admin sub-routes
 */

import { useEffect, useState } from "react";
import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
  Link,
  useNavigate,
  useLocation,
} from "react-router-dom";
import { useAuthStore } from "./store/authStore";
import { RouteGuard } from "./components/shared/RouteGuard";
import { UserRole } from "./types/enums";
import { useKeyboardShortcuts } from "./hooks/useKeyboardShortcuts";
import { ShortcutsHelp } from "./components/shared/ShortcutsHelp";
import { getSystemStatus, type SystemStatusResponse } from "./services/system";
import { OnboardingChecklist } from "./components/shared/OnboardingChecklist";

// Pages
import { CataloguePage } from "./pages/CataloguePage";
import { ResourceDetailPage } from "./pages/ResourceDetailPage";
import { QuestionBrowserPage } from "./pages/QuestionBrowserPage";
import { FavouritesPage } from "./pages/FavouritesPage";
import { CollectionsPage } from "./pages/CollectionsPage";
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";
import { AdminPage } from "./pages/AdminPage";
import BuilderPage from "./pages/BuilderPage";
import HeatmapPage from "./pages/HeatmapPage";
import DraftsPage from "./pages/DraftsPage";
import { HomePage } from "./pages/HomePage";
import { SetupWizardPage } from "./pages/SetupWizardPage";

// ---------------------------------------------------------------------------
// NavBar — role-based navigation (Phase 15)
// ---------------------------------------------------------------------------

interface NavItem {
  label: string;
  to: string;
  roles: "all" | "authenticated" | UserRole[];
}

const NAV_ITEMS: NavItem[] = [
  { label: "Home", to: "/", roles: "all" },
  { label: "Browse Papers", to: "/catalogue", roles: "all" },
  { label: "Questions", to: "/questions", roles: "all" },
  { label: "Favourites", to: "/favourites", roles: "authenticated" },
  { label: "Collections", to: "/collections", roles: "authenticated" },
  {
    label: "Builder",
    to: "/builder",
    roles: [UserRole.TEACHER, UserRole.ELEVATED_TEACHER, UserRole.ADMINISTRATOR],
  },
  {
    label: "Drafts",
    to: "/drafts",
    roles: [UserRole.TEACHER, UserRole.ELEVATED_TEACHER, UserRole.ADMINISTRATOR],
  },
  {
    label: "Coverage",
    to: "/heatmap",
    roles: [UserRole.TEACHER, UserRole.ELEVATED_TEACHER, UserRole.ADMINISTRATOR],
  },
  { label: "Admin Panel", to: "/admin", roles: [UserRole.ADMINISTRATOR] },
];

function NavBar() {
  const { isAuthenticated, user, logout } = useAuthStore();
  const navigate = useNavigate();
  const location = useLocation();

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const isVisible = (item: NavItem): boolean => {
    if (item.roles === "all") return true;
    if (!isAuthenticated || !user) return false;
    if (item.roles === "authenticated") return true;
    return (item.roles as UserRole[]).includes(user.role as UserRole);
  };

  return (
    <nav
      className="bg-white border-b border-gray-200 px-4 py-2 flex items-center justify-between"
      aria-label="Main navigation"
    >
      <div className="flex items-center gap-5">
        <Link to="/" className="text-lg font-bold text-blue-700">
          Exam Platform
        </Link>
        <div className="flex items-center gap-4">
          {NAV_ITEMS.map((item) =>
            isVisible(item) ? (
              <Link
                key={item.to}
                to={item.to}
                aria-current={location.pathname === item.to ? "page" : undefined}
                className={`text-sm hover:text-blue-600 transition-colors ${
                  location.pathname === item.to
                    ? "text-blue-700 font-medium"
                    : "text-gray-600"
                }`}
              >
                {item.label}
              </Link>
            ) : null
          )}
        </div>
      </div>
      <div className="flex items-center gap-3">
        {isAuthenticated && user ? (
          <>
            <span className="text-sm text-gray-600">{user.username}</span>
            <button
              onClick={handleLogout}
              className="text-sm text-gray-500 hover:text-red-600 transition-colors"
            >
              Logout
            </button>
          </>
        ) : (
          <>
            <Link to="/login" className="text-sm text-gray-600 hover:text-blue-600">
              Login
            </Link>
            <Link
              to="/register"
              className="text-sm bg-blue-600 text-white px-3 py-1 rounded hover:bg-blue-700"
            >
              Register
            </Link>
          </>
        )}
      </div>
    </nav>
  );
}

// ---------------------------------------------------------------------------
// AppContent — main shell with routing and first-run redirect
// ---------------------------------------------------------------------------

function AppContent() {
  const { checkSession, isAuthenticated, user } = useAuthStore();
  const [systemStatus, setSystemStatus] = useState<SystemStatusResponse | null>(null);
  const [statusLoaded, setStatusLoaded] = useState(false);
  const location = useLocation();

  useEffect(() => {
    checkSession();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    getSystemStatus()
      .then((s) => setSystemStatus(s))
      .catch(() => setSystemStatus(null))
      .finally(() => setStatusLoaded(true));
  }, []);

  const { isHelpOpen, closeHelp } = useKeyboardShortcuts({
    context: "global",
    onAction: (action: string) => {
      if (import.meta.env.DEV) {
        console.warn(`[KeyboardShortcuts] Unhandled global action: ${action}`);
      }
    },
  });

  const isFirstRun = statusLoaded && systemStatus?.is_first_run === true;
  const isAdmin = user?.role === UserRole.ADMINISTRATOR;
  const isSetupRoute = location.pathname === "/setup";

  // During first run: redirect unauthenticated users to /setup
  if (isFirstRun && !isAuthenticated && !isSetupRoute) {
    return <Navigate to="/setup" replace />;
  }

  // Setup wizard is outside the main layout (no NavBar)
  if (isSetupRoute) {
    return <SetupWizardPage />;
  }

  const onboardingDismissed = localStorage.getItem("onboarding_dismissed") === "true";
  const showOnboarding = isAdmin && !onboardingDismissed;

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Skip navigation for WCAG 2.1 AA */}
      <a href="#main-content" className="skip-nav">
        Skip to main content
      </a>

      <NavBar />

      {/* Global shortcuts help overlay */}
      <ShortcutsHelp isOpen={isHelpOpen} onClose={closeHelp} />

      {/* Onboarding checklist widget (admin only, dismissible) */}
      {showOnboarding && systemStatus && (
        <OnboardingChecklist systemStatus={systemStatus} />
      )}

      <main id="main-content">
        <Routes>
          {/* Public routes */}
          <Route
            path="/"
            element={
              <HomePage systemStatus={systemStatus} statusLoaded={statusLoaded} />
            }
          />
          <Route path="/catalogue" element={<CataloguePage />} />
          <Route path="/catalogue/:id" element={<ResourceDetailPage />} />
          <Route path="/questions" element={<QuestionBrowserPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />

          {/* Protected routes — any authenticated user */}
          <Route
            path="/favourites"
            element={
              <RouteGuard>
                <FavouritesPage />
              </RouteGuard>
            }
          />
          <Route
            path="/collections"
            element={
              <RouteGuard>
                <CollectionsPage />
              </RouteGuard>
            }
          />

          {/* Protected routes — Teacher+ */}
          <Route
            path="/builder"
            element={
              <RouteGuard
                allowedRoles={[
                  UserRole.TEACHER,
                  UserRole.ELEVATED_TEACHER,
                  UserRole.ADMINISTRATOR,
                ]}
              >
                <BuilderPage />
              </RouteGuard>
            }
          />
          <Route
            path="/builder/:paperId"
            element={
              <RouteGuard
                allowedRoles={[
                  UserRole.TEACHER,
                  UserRole.ELEVATED_TEACHER,
                  UserRole.ADMINISTRATOR,
                ]}
              >
                <BuilderPage />
              </RouteGuard>
            }
          />
          <Route
            path="/drafts"
            element={
              <RouteGuard
                allowedRoles={[
                  UserRole.TEACHER,
                  UserRole.ELEVATED_TEACHER,
                  UserRole.ADMINISTRATOR,
                ]}
              >
                <DraftsPage />
              </RouteGuard>
            }
          />
          <Route
            path="/heatmap"
            element={
              <RouteGuard
                allowedRoles={[
                  UserRole.TEACHER,
                  UserRole.ELEVATED_TEACHER,
                  UserRole.ADMINISTRATOR,
                ]}
              >
                <HeatmapPage />
              </RouteGuard>
            }
          />

          {/* Admin routes — requires Administrator role */}
          <Route
            path="/admin"
            element={
              <RouteGuard allowedRoles={[UserRole.ADMINISTRATOR]}>
                <AdminPage />
              </RouteGuard>
            }
          />
          <Route
            path="/admin/*"
            element={
              <RouteGuard allowedRoles={[UserRole.ADMINISTRATOR]}>
                <AdminPage />
              </RouteGuard>
            }
          />

          {/* Fallback */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}

function App() {
  return (
    <BrowserRouter>
      <AppContent />
    </BrowserRouter>
  );
}

export default App;
