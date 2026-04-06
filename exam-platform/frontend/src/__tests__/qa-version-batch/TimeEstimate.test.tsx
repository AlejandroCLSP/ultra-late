/**
 * TimeEstimate.test.tsx — Unit tests for the TimeEstimate component.
 */

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { TimeEstimate } from "../../components/paper-builder/TimeEstimate";

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe("TimeEstimate", () => {
  const onChange = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows auto-estimate equal to total marks", () => {
    render(
      <TimeEstimate totalMarks={60} durationMinutes={null} onChange={onChange} />
    );
    expect(screen.getByTestId("auto-estimate-value")).toHaveTextContent("60 min");
  });

  it("displays 0 when total marks is 0", () => {
    render(
      <TimeEstimate totalMarks={0} durationMinutes={null} onChange={onChange} />
    );
    expect(screen.getByTestId("auto-estimate-value")).toHaveTextContent("0 min");
  });

  it("shows override value in effective duration when set", () => {
    render(
      <TimeEstimate totalMarks={60} durationMinutes={75} onChange={onChange} />
    );
    expect(screen.getByTestId("effective-duration-value")).toHaveTextContent("75 min");
  });

  it("shows auto-estimate in effective duration when override is null", () => {
    render(
      <TimeEstimate totalMarks={45} durationMinutes={null} onChange={onChange} />
    );
    expect(screen.getByTestId("effective-duration-value")).toHaveTextContent("45 min");
  });

  it("shows warning when override differs > 20% from estimate", async () => {
    render(
      <TimeEstimate totalMarks={60} durationMinutes={null} onChange={onChange} />
    );

    const input = screen.getByTestId("duration-override-input");
    await userEvent.clear(input);
    await userEvent.type(input, "90"); // 50% deviation

    // Warning should appear
    await waitFor(() =>
      expect(screen.getByTestId("duration-warning")).toBeInTheDocument()
    );
  });

  it("does not show warning when override is within 20%", async () => {
    render(
      <TimeEstimate totalMarks={60} durationMinutes={null} onChange={onChange} />
    );

    const input = screen.getByTestId("duration-override-input");
    await userEvent.clear(input);
    await userEvent.type(input, "70"); // ~16.7% deviation

    // No warning
    expect(screen.queryByTestId("duration-warning")).not.toBeInTheDocument();
  });

  it("calls onChange with null when cleared", async () => {
    render(
      <TimeEstimate totalMarks={60} durationMinutes={75} onChange={onChange} />
    );

    const clearBtn = screen.getByTestId("duration-clear-btn");
    await userEvent.click(clearBtn);

    expect(onChange).toHaveBeenCalledWith(null);
  });

  it("calls onChange with number on blur", async () => {
    render(
      <TimeEstimate totalMarks={60} durationMinutes={null} onChange={onChange} />
    );

    const input = screen.getByTestId("duration-override-input");
    await userEvent.type(input, "80");
    await userEvent.tab(); // trigger blur

    expect(onChange).toHaveBeenCalledWith(80);
  });

  it("renders cover page toggle when onToggleCoverPage provided", () => {
    const onToggle = vi.fn();
    render(
      <TimeEstimate
        totalMarks={60}
        durationMinutes={null}
        onChange={onChange}
        onToggleCoverPage={onToggle}
        showOnCoverPage={false}
      />
    );
    expect(screen.getByTestId("show-on-cover-checkbox")).toBeInTheDocument();
  });

  it("does not render cover page toggle when onToggleCoverPage not provided", () => {
    render(
      <TimeEstimate totalMarks={60} durationMinutes={null} onChange={onChange} />
    );
    expect(screen.queryByTestId("show-on-cover-checkbox")).not.toBeInTheDocument();
  });

  it("calls onToggleCoverPage when checkbox clicked", async () => {
    const onToggle = vi.fn();
    render(
      <TimeEstimate
        totalMarks={60}
        durationMinutes={null}
        onChange={onChange}
        onToggleCoverPage={onToggle}
        showOnCoverPage={false}
      />
    );

    await userEvent.click(screen.getByTestId("show-on-cover-checkbox"));
    expect(onToggle).toHaveBeenCalledWith(true);
  });
});
