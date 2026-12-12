import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ProtectedRoute } from "@/components/ProtectedRoute";

const authState = vi.hoisted(() => ({
  isAuthenticated: false,
  isLoading: false,
  isStaff: false,
}));

vi.mock("@/contexts/AuthContext", () => ({
  useAuth: () => authState,
}));

function renderRoute(staffOnly = false) {
  return render(
    <MemoryRouter initialEntries={["/protected"]}>
      <Routes>
        <Route element={<ProtectedRoute staffOnly={staffOnly} />}>
          <Route path="/protected" element={<div>Protected content</div>} />
        </Route>
        <Route path="/login" element={<div>Login page</div>} />
        <Route path="/" element={<div>Dashboard</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("ProtectedRoute", () => {
  beforeEach(() => {
    authState.isAuthenticated = false;
    authState.isLoading = false;
    authState.isStaff = false;
  });

  it("shows a session check instead of protected content while loading", () => {
    authState.isLoading = true;
    renderRoute();
    expect(screen.getByText("Checking your session…")).toBeInTheDocument();
  });

  it("redirects unauthenticated users to login", () => {
    renderRoute();
    expect(screen.getByText("Login page")).toBeInTheDocument();
  });

  it("redirects non-staff users away from staff routes", () => {
    authState.isAuthenticated = true;
    renderRoute(true);
    expect(screen.getByText("Dashboard")).toBeInTheDocument();
  });

  it("allows staff users on staff routes", () => {
    authState.isAuthenticated = true;
    authState.isStaff = true;
    renderRoute(true);
    expect(screen.getByText("Protected content")).toBeInTheDocument();
  });
});
