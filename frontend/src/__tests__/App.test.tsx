import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import App from "../App";

beforeEach(() => {
  sessionStorage.clear();
  window.history.replaceState(null, "", "/login");
});

afterEach(() => {
  cleanup();
});

describe("authentication routes", () => {
  it("redirects unauthenticated users from protected pages to login", async () => {
    window.history.replaceState(null, "", "/documents");

    render(<App />);

    expect(await screen.findByRole("heading", { name: "Welcome back." })).toBeTruthy();
    expect(window.location.pathname).toBe("/login");
  });

  it("switches between login and registration without submitting", async () => {
    const user = userEvent.setup();
    render(<App />);

    await user.click(screen.getByRole("button", { name: "Create an account" }));

    expect(screen.getByRole("heading", { name: "Create your workspace." })).toBeTruthy();
    expect(screen.getByLabelText("Full name")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Create account" })).toBeTruthy();
  });
});
