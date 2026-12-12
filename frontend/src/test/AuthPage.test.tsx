import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthPage } from "@/pages/AuthPage";

const authMocks = vi.hoisted(() => ({
  login: vi.fn(),
  register: vi.fn(),
  logout: vi.fn(),
}));

vi.mock("@/contexts/AuthContext", () => ({
  useAuth: () => authMocks,
}));

function renderAuthPage(initialMode: "login" | "register" = "login") {
  return render(
    <MemoryRouter>
      <AuthPage initialMode={initialMode} />
    </MemoryRouter>,
  );
}

describe("AuthPage account modes", () => {
  afterEach(() => {
    cleanup();
  });

  beforeEach(() => {
    vi.clearAllMocks();
    authMocks.login.mockResolvedValue({ role: "student" });
    authMocks.register.mockResolvedValue(undefined);
    authMocks.logout.mockResolvedValue(undefined);
  });

  it("only offers public registration in Student mode", () => {
    renderAuthPage();
    expect(screen.getByRole("tab", { name: "Register" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "Admin / Staff" }));

    expect(screen.queryByRole("tab", { name: "Register" })).not.toBeInTheDocument();
    expect(screen.getByText(/Public staff registration is disabled/)).toBeInTheDocument();
  });

  it("rejects a student account entered through Admin / Staff sign-in", async () => {
    renderAuthPage();
    fireEvent.click(screen.getByRole("tab", { name: "Admin / Staff" }));
    fireEvent.change(screen.getByLabelText("College Email"), {
      target: { value: "student@campus.example" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "password123" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign In as Admin / Staff" }));

    await waitFor(() => expect(authMocks.logout).toHaveBeenCalledOnce());
    expect(
      screen.getByText("This is a Student account. Choose the Student sign-in option."),
    ).toBeInTheDocument();
  });

  it("rejects a staff account entered through Student sign-in", async () => {
    authMocks.login.mockResolvedValue({ role: "admin" });
    renderAuthPage();
    fireEvent.change(screen.getByLabelText("College Email"), {
      target: { value: "admin@campus.example" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "password123" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign In as Student" }));

    await waitFor(() => expect(authMocks.logout).toHaveBeenCalledOnce());
    expect(
      screen.getByText("This is an Admin/Staff account. Choose the Admin / Staff sign-in option."),
    ).toBeInTheDocument();
  });

  it("keeps student registration available in Student mode", () => {
    renderAuthPage("register");

    expect(screen.getByLabelText("Full Name")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Create Student Account" })).toBeInTheDocument();
  });
});
