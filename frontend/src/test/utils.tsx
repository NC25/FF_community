/** Test helpers: a fake backend and a way to render pages at a given address. */
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import App from "../App";
import type { Question, QuestionSummary, User } from "../api";
import { AuthProvider } from "../auth";

type Handler = (req: { url: URL; method: string; body: any; user: string | null }) => { status?: number; body: unknown };

/** Routes like "GET /feed" or "POST /votes" -> handler. Unknown routes answer 404. Returns the
 *  list of requests made, so tests can check what was sent. */
export function mockApi(routes: Record<string, Handler>) {
  const calls: { method: string; path: string; body: any; user: string | null }[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = new URL(String(input));
    const method = init.method ?? "GET";
    const headers = (init.headers ?? {}) as Record<string, string>;
    const body = init.body ? JSON.parse(String(init.body)) : undefined;
    const user = headers["X-Dev-User"] ?? null;
    calls.push({ method, path: url.pathname + url.search, body, user });
    const key = `${method} ${url.pathname}`;
    const handler =
      routes[key] ??
      Object.entries(routes).find(([k]) => {
        const [m, pattern] = k.split(" ");
        return m === method && new RegExp(`^${pattern.replace(/:\w+/g, "[^/]+")}$`).test(url.pathname);
      })?.[1];
    const res = handler ? handler({ url, method, body, user }) : { status: 404, body: { detail: "Not found" } };
    const status = res.status ?? 200;
    return { ok: status < 400, status, json: async () => res.body } as Response;
  });
  vi.stubGlobal("fetch", fetchMock);
  return calls;
}

export function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>,
  );
}

export function logInAs(username: string) {
  localStorage.setItem("ff_dev_user", username);
}

export const alice: User = { id: 1, username: "alice", reputation: 40 };
export const bob: User = { id: 2, username: "bob", reputation: 15 };

/** Answers /me for whoever's logged in. */
export function meRoute(users: User[] = [alice, bob]): Record<string, Handler> {
  return {
    "GET /me": ({ user }) => {
      const found = users.find((u) => u.username === user);
      return found ? { body: found } : { status: 401, body: { detail: "Log in first" } };
    },
  };
}

export function summary(overrides: Partial<QuestionSummary> = {}): QuestionSummary {
  return {
    id: 1,
    author: alice,
    title: "Start Bijan or Saquon this week?",
    tags: ["start-sit"],
    players: [{ id: "9509", full_name: "Bijan Robinson", position: "RB", team: "ATL" }],
    status: "open",
    score: 3,
    answer_count: 1,
    league_name: "Office League",
    scoring_format: "ppr",
    created_at: new Date(Date.now() - 2 * 3600 * 1000).toISOString(),
    ...overrides,
  };
}

export function question(overrides: Partial<Question> = {}): Question {
  return {
    ...summary(),
    body: "Full PPR, need points.",
    context: null,
    my_vote: 0,
    answers: [],
    ...overrides,
  };
}
