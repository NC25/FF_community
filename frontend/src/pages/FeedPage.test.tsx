import { fireEvent, screen } from "@testing-library/react";
import { mockApi, meRoute, renderAt, summary } from "../test/utils";

test("shows questions with their players, league and counts", async () => {
  mockApi({ ...meRoute(), "GET /feed": () => ({ body: { items: [summary()], next_cursor: null } }) });
  renderAt("/");
  expect(await screen.findByRole("link", { name: "Start Bijan or Saquon this week?" })).toHaveAttribute("href", "/questions/1");
  expect(screen.getByText("Bijan Robinson")).toBeInTheDocument();
  expect(screen.getByText("Office League · PPR")).toBeInTheDocument();
  expect(screen.getByText("1 answer")).toBeInTheDocument();
  expect(screen.getByText(/alice · 2h ago/)).toBeInTheDocument();
});

test("the Unanswered tab asks for unanswered questions", async () => {
  const calls = mockApi({ ...meRoute(), "GET /feed": () => ({ body: { items: [], next_cursor: null } }) });
  renderAt("/");
  fireEvent.click(await screen.findByRole("tab", { name: "Unanswered" }));
  expect(await screen.findByText(/Every question has an answer/)).toBeInTheDocument();
  expect(calls.map((c) => c.path)).toContain("/feed?filter=unanswered");
});

test("Load more fetches the next page", async () => {
  mockApi({
    ...meRoute(),
    "GET /feed": ({ url }) =>
      url.searchParams.get("cursor")
        ? { body: { items: [summary({ id: 2, title: "An older question here" })], next_cursor: null } }
        : { body: { items: [summary()], next_cursor: "abc" } },
  });
  renderAt("/");
  fireEvent.click(await screen.findByRole("button", { name: "Load more" }));
  expect(await screen.findByText("An older question here")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Load more" })).not.toBeInTheDocument();
});

test("a clear message, and a retry, when the server is down", async () => {
  let up = false;
  vi.stubGlobal("fetch", vi.fn(async () => {
    if (!up) throw new TypeError("Failed to fetch");
    return { ok: true, status: 200, json: async () => ({ items: [summary()], next_cursor: null }) } as Response;
  }));
  renderAt("/");
  expect(await screen.findByRole("alert")).toHaveTextContent("Can't reach the server");
  up = true;
  fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("Start Bijan or Saquon this week?")).toBeInTheDocument();
});
