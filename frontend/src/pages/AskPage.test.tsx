import { fireEvent, screen, waitFor } from "@testing-library/react";
import { logInAs, mockApi, meRoute, question, renderAt } from "../test/utils";

const BIJAN = { id: "9509", full_name: "Bijan Robinson", position: "RB", team: "ATL" };

test("asks a question with players and tags, then opens it", async () => {
  logInAs("alice");
  const calls = mockApi({
    ...meRoute(),
    "GET /players/search": () => ({ body: [BIJAN] }),
    "POST /questions": ({ body }) => ({ status: 201, body: question({ id: 42, title: body.title }) }),
    "GET /questions/42": () => ({ body: question({ id: 42, title: "Start Bijan or bench him?" }) }),
  });
  renderAt("/ask");

  fireEvent.change(await screen.findByLabelText("Question"), { target: { value: "Start Bijan or bench him?" } });
  fireEvent.change(screen.getByLabelText("Details"), { target: { value: "PPR league." } });
  fireEvent.change(screen.getByLabelText("Search players"), { target: { value: "bij" } });
  fireEvent.click(await screen.findByRole("option", { name: /Bijan Robinson/ }));
  expect(screen.getByRole("button", { name: "Remove Bijan Robinson" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "#start-sit" }));
  fireEvent.click(screen.getByRole("button", { name: "Post question" }));

  expect(await screen.findByRole("heading", { name: "Start Bijan or bench him?" })).toBeInTheDocument();
  const post = calls.find((c) => c.method === "POST" && c.path === "/questions")!;
  expect(post.body).toEqual({ title: "Start Bijan or bench him?", body: "PPR league.", tags: ["start-sit"], player_ids: ["9509"] });
  expect(post.user).toBe("alice");
});

test("explains what's missing instead of posting", async () => {
  logInAs("alice");
  const calls = mockApi({ ...meRoute() });
  renderAt("/ask");
  fireEvent.change(await screen.findByLabelText("Question"), { target: { value: "Too short" } });
  fireEvent.click(screen.getByRole("button", { name: "Post question" }));
  expect(screen.getByText("Title needs at least 10 characters")).toBeInTheDocument();
  expect(screen.getByText("Add some details")).toBeInTheDocument();
  await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(false));
});

test("shows the server's reason when posting fails", async () => {
  logInAs("alice");
  mockApi({
    ...meRoute(),
    "POST /questions": () => ({ status: 429, body: { detail: "You've hit the limit of 10 questions per hour." } }),
  });
  renderAt("/ask");
  fireEvent.change(await screen.findByLabelText("Question"), { target: { value: "A perfectly fine question?" } });
  fireEvent.change(screen.getByLabelText("Details"), { target: { value: "Details" } });
  fireEvent.click(screen.getByRole("button", { name: "Post question" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("limit of 10 questions per hour");
});
