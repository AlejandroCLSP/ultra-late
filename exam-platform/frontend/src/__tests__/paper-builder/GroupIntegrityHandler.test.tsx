/**
 * T187 — Unit tests for GroupIntegrityHandler components.
 */

import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import {
  GroupAddedToast,
  RemoveGroupModal,
  GroupLockIcon,
} from "../../components/paper-builder/GroupIntegrityHandler";

describe("GroupAddedToast", () => {
  it("renders with correct group size", () => {
    render(<GroupAddedToast groupSize={3} onDismiss={vi.fn()} />);
    expect(screen.getByTestId("group-added-toast")).toBeInTheDocument();
    expect(screen.getByText(/3 parts/)).toBeInTheDocument();
  });

  it("calls onDismiss when dismiss button clicked", () => {
    const onDismiss = vi.fn();
    render(<GroupAddedToast groupSize={2} onDismiss={onDismiss} />);
    fireEvent.click(screen.getByLabelText("Dismiss"));
    expect(onDismiss).toHaveBeenCalledOnce();
  });

  it("has role=status for accessibility", () => {
    render(<GroupAddedToast groupSize={2} onDismiss={vi.fn()} />);
    expect(screen.getByRole("status")).toBeInTheDocument();
  });
});

describe("RemoveGroupModal", () => {
  it("renders with correct group size in message", () => {
    render(<RemoveGroupModal groupSize={4} onConfirm={vi.fn()} onCancel={vi.fn()} />);
    expect(screen.getByTestId("remove-group-modal")).toBeInTheDocument();
    expect(screen.getByText(/group of 4/)).toBeInTheDocument();
  });

  it("calls onConfirm when confirm button is clicked", () => {
    const onConfirm = vi.fn();
    render(<RemoveGroupModal groupSize={3} onConfirm={onConfirm} onCancel={vi.fn()} />);
    fireEvent.click(screen.getByTestId("confirm-remove-group-btn"));
    expect(onConfirm).toHaveBeenCalledOnce();
  });

  it("calls onCancel when keep all parts button is clicked", () => {
    const onCancel = vi.fn();
    render(<RemoveGroupModal groupSize={3} onConfirm={vi.fn()} onCancel={onCancel} />);
    fireEvent.click(screen.getByText("Keep all parts"));
    expect(onCancel).toHaveBeenCalledOnce();
  });

  it("shows remove all N parts text on confirm button", () => {
    render(<RemoveGroupModal groupSize={5} onConfirm={vi.fn()} onCancel={vi.fn()} />);
    expect(screen.getByTestId("confirm-remove-group-btn")).toHaveTextContent("Remove all 5 parts");
  });
});

describe("GroupLockIcon", () => {
  it("renders lock icon", () => {
    render(<GroupLockIcon />);
    expect(screen.getByTestId("group-lock-icon")).toBeInTheDocument();
  });

  it("has descriptive title for accessibility", () => {
    render(<GroupLockIcon />);
    expect(screen.getByTitle(/multi-part group/i)).toBeInTheDocument();
  });
});
