import { render, screen } from "@testing-library/react";
import { afterEach, vi } from "vitest";
import App from "./App";

afterEach(() => vi.unstubAllGlobals());

test("shows API OK when the backend answers", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => ({ status: "ok" }) }));
  render(<App />);
  expect(await screen.findByText("API OK")).toBeInTheDocument();
});

test("shows a clear message when the backend is down", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
  render(<App />);
  expect(await screen.findByText(/Can't reach the API/)).toBeInTheDocument();
});

test("treats an error response as down", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, json: async () => ({}) }));
  render(<App />);
  expect(await screen.findByText(/Can't reach the API/)).toBeInTheDocument();
});
