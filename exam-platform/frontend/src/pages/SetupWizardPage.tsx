/**
 * pages/SetupWizardPage.tsx — First-run setup wizard (full-screen, no NavBar).
 *
 * Four steps:
 *   1. Create Admin Account
 *   2. Configure Subjects to Crawl
 *   3. Trigger First Crawl
 *   4. Live Crawl Progress
 */

import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useSetupStore } from "../store/setupStore";
import { useAuthStore } from "../store/authStore";
import { authService } from "../services/auth";
import { api, ApiError } from "../services/api";
import { WizardStep } from "../components/setup/WizardStep";
import { SubjectSelector } from "../components/setup/SubjectSelector";
import { CrawlProgress } from "../components/setup/CrawlProgress";

// ---------------------------------------------------------------------------
// Step 1: Create Admin Account
// ---------------------------------------------------------------------------

function Step1CreateAdmin() {
  const { nextStep, setAdminCreated } = useSetupStore();
  const { login: storeLogin } = useAuthStore();
  const navigate = useNavigate();

  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [isLoading, setIsLoading] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);

  const validate = () => {
    const errs: Record<string, string> = {};
    if (username.length < 3) errs.username = "Username must be at least 3 characters.";
    if (!email.includes("@")) errs.email = "Please enter a valid email address.";
    if (password.length < 8) errs.password = "Password must be at least 8 characters.";
    if (password !== confirmPassword) errs.confirmPassword = "Passwords do not match.";
    return errs;
  };

  const handleSubmit = async (e?: React.FormEvent) => {
    e?.preventDefault();
    const errs = validate();
    if (Object.keys(errs).length > 0) {
      setErrors(errs);
      return;
    }

    setIsLoading(true);
    setServerError(null);
    try {
      const response = await authService.setup({ username, email, password });
      // Store token
      localStorage.setItem("exam_platform_token", response.token);
      // Update auth store
      await storeLogin({ username, password });
      setAdminCreated(true);
      nextStep();
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        navigate("/login");
      } else {
        setServerError(err instanceof Error ? err.message : "Setup failed. Please try again.");
      }
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <WizardStep
      heading="Welcome to Exam Platform"
      subheading="Let's get your platform set up. First, create your administrator account."
      stepNumber={1}
      totalSteps={4}
      onNext={handleSubmit}
      nextLabel="Create Account"
      nextDisabled={isLoading}
      isLoading={isLoading}
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {serverError && (
          <div className="p-3 bg-red-50 border border-red-200 rounded text-red-700 text-sm">
            {serverError}
          </div>
        )}

        <div>
          <label htmlFor="setup-username" className="block text-sm font-medium text-gray-700 mb-1">
            Username
          </label>
          <input
            id="setup-username"
            type="text"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            minLength={3}
            required
            className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          {errors.username && <p className="text-xs text-red-600 mt-1">{errors.username}</p>}
        </div>

        <div>
          <label htmlFor="setup-email" className="block text-sm font-medium text-gray-700 mb-1">
            Email
          </label>
          <input
            id="setup-email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          {errors.email && <p className="text-xs text-red-600 mt-1">{errors.email}</p>}
        </div>

        <div>
          <label htmlFor="setup-password" className="block text-sm font-medium text-gray-700 mb-1">
            Password
          </label>
          <input
            id="setup-password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            minLength={8}
            required
            className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          {errors.password && <p className="text-xs text-red-600 mt-1">{errors.password}</p>}
        </div>

        <div>
          <label htmlFor="setup-confirm" className="block text-sm font-medium text-gray-700 mb-1">
            Confirm Password
          </label>
          <input
            id="setup-confirm"
            type="password"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            required
            className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          {errors.confirmPassword && (
            <p className="text-xs text-red-600 mt-1">{errors.confirmPassword}</p>
          )}
        </div>
      </form>
    </WizardStep>
  );
}

// ---------------------------------------------------------------------------
// Step 2: Configure Subjects
// ---------------------------------------------------------------------------

function Step2Subjects() {
  const { nextStep, prevStep, selectedSubjects, setSelectedSubjects } = useSetupStore();

  return (
    <WizardStep
      heading="Choose what to crawl"
      subheading="Select the exam boards, subjects, and levels you want to populate."
      stepNumber={2}
      totalSteps={4}
      onBack={prevStep}
      onNext={nextStep}
      nextDisabled={selectedSubjects.length === 0}
    >
      <SubjectSelector
        selectedSubjects={selectedSubjects}
        onChange={setSelectedSubjects}
      />
      {selectedSubjects.length === 0 && (
        <p className="text-sm text-amber-600 mt-3">
          Select at least one subject to continue.
        </p>
      )}
    </WizardStep>
  );
}

// ---------------------------------------------------------------------------
// Step 3: Trigger Crawl
// ---------------------------------------------------------------------------

function Step3TriggerCrawl() {
  const { prevStep, nextStep, selectedSubjects, setCrawlId } = useSetupStore();
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleStartCrawl = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const result = await api.post<{ task_id: string; boards: string[]; status: string }>(
        "/admin/crawl/trigger",
        {
          subjects: selectedSubjects,
          crawl_type: "incremental",
        }
      );
      // Use a placeholder crawl ID since the async task may not have one yet
      // The progress panel will handle missing IDs gracefully
      setCrawlId(1);
      nextStep();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start crawl.");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <WizardStep
      heading="Start your first crawl"
      subheading="We'll now fetch real past papers from the exam boards you selected."
      stepNumber={3}
      totalSteps={4}
      onBack={prevStep}
      onNext={handleStartCrawl}
      nextLabel="Start Crawl"
      isLoading={isLoading}
    >
      <div className="space-y-4">
        {error && (
          <div className="p-3 bg-red-50 border border-red-200 rounded text-red-700 text-sm">
            {error}
          </div>
        )}

        <div className="bg-gray-50 rounded-lg p-4">
          <h3 className="text-sm font-medium text-gray-700 mb-2">Selected subjects:</h3>
          <ul className="space-y-1">
            {selectedSubjects.map((s, i) => (
              <li key={i} className="text-sm text-gray-600">
                {s.board.toUpperCase()} — {s.subject} ({s.level})
              </li>
            ))}
          </ul>
        </div>
      </div>
    </WizardStep>
  );
}

// ---------------------------------------------------------------------------
// Step 4: Live Crawl Progress
// ---------------------------------------------------------------------------

function Step4Progress() {
  const { crawlId } = useSetupStore();
  const navigate = useNavigate();

  const handleContinue = () => {
    navigate("/admin");
  };

  return (
    <WizardStep
      heading="Crawling in progress..."
      subheading="We're fetching real past papers from the exam boards you selected."
      stepNumber={4}
      totalSteps={4}
    >
      {crawlId ? (
        <CrawlProgress crawlId={crawlId} onContinue={handleContinue} />
      ) : (
        <div className="space-y-4">
          <p className="text-sm text-gray-500">
            Crawl started. You can navigate to the admin panel to monitor progress.
          </p>
          <button
            type="button"
            onClick={handleContinue}
            className="px-6 py-3 bg-blue-600 text-white font-medium rounded-lg hover:bg-blue-700 transition-colors"
          >
            Continue to Dashboard
          </button>
        </div>
      )}
    </WizardStep>
  );
}

// ---------------------------------------------------------------------------
// SetupWizardPage — main page
// ---------------------------------------------------------------------------

export function SetupWizardPage() {
  const { currentStep } = useSetupStore();

  return (
    <div className="min-h-screen bg-white">
      {/* Skip nav */}
      <a
        href="#wizard-content"
        className="sr-only focus:not-sr-only focus:absolute focus:p-2 focus:bg-blue-600 focus:text-white focus:z-50"
      >
        Skip to wizard content
      </a>

      {currentStep === 1 && <Step1CreateAdmin />}
      {currentStep === 2 && <Step2Subjects />}
      {currentStep === 3 && <Step3TriggerCrawl />}
      {currentStep === 4 && <Step4Progress />}
    </div>
  );
}
