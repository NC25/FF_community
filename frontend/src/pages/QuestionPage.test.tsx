import { fireEvent, screen, within } from "@testing-library/react";
import type { Answer } from "../api";
import { alice, bob, logInAs, mockApi, meRoute, question, renderAt } from "../test/utils";

function answer(overrides: Partial<Answer> = {}): Answer {
  return { id: 10, author: bob, body: "Start Bijan.", score: 2, is_best: false, my_vote: 0, created_at: new Date().toISOString(), comments: [], ...overrides };
}

test("shows the question, its league context and answers", async () => {
  mockApi({
    ...meRoute(),
    "GET /questions/1": () => ({
      body: question({
        context: {
          league: { name: "Office League", platform: "manual", season: 2026, scoring_format: "ppr", settings: {} },
          team_name: "Alice FC",
          record: { wins: 7, losses: 6, ties: 0 },
          roster: [{ id: "9509", name: "Bijan Robinson", position: "RB", team: "ATL", slot: "starter" }],
        },
        answers: [answer({ is_best: true, comments: [{ id: 1, author: alice, body: "Thanks!", created_at: new Date().toISOString() }] })],
      }),
    }),
  });
  renderAt("/questions/1");
  expect(await screen.findByRole("heading", { name: "Start Bijan or Saquon this week?" })).toBeInTheDocument();
  expect(screen.getByText(/Office League/, { selector: "strong" })).toBeInTheDocument();
  expect(screen.getByText(/7-\s*6/)).toBeInTheDocument();
  const best = screen.getByRole("article", { name: "Best answer" });
  expect(within(best).getByText("Start Bijan.")).toBeInTheDocument();
  expect(within(best).getByText("Thanks!")).toBeInTheDocument();
  expect(screen.getByText(/to answer/)).toBeInTheDocument(); // logged out: "Log in to answer", no form
  expect(screen.queryByLabelText("Your answer")).not.toBeInTheDocument();
});

test("voting sends the vote and shows the new score; clicking again removes it", async () => {
  logInAs("alice");
  const calls = mockApi({
    ...meRoute(),
    "GET /questions/1": () => ({ body: question({ answers: [answer()] }) }),
    "POST /votes": ({ body }) => ({ body: { ...body, score: 2 + body.value } }),
  });
  renderAt("/questions/1");
  const up = await screen.findByRole("button", { name: "Upvote answer" });
  fireEvent.click(up);
  expect(await screen.findByText("3")).toBeInTheDocument();
  expect(up).toHaveAttribute("aria-pressed", "true");
  fireEvent.click(up);
  expect(await screen.findByText("2", { selector: ".vote-score" })).toBeInTheDocument();
  expect(calls.filter((c) => c.path === "/votes").map((c) => c.body.value)).toEqual([1, 0]);
});

test("you can't vote on your own question", async () => {
  logInAs("alice");
  mockApi({ ...meRoute(), "GET /questions/1": () => ({ body: question() }) });
  renderAt("/questions/1");
  expect(await screen.findByRole("button", { name: "Upvote question" })).toBeDisabled();
});

test("only the asker sees 'Pick as best answer', and picking it marks the answer", async () => {
  logInAs("alice");
  mockApi({
    ...meRoute(),
    "GET /questions/1": () => ({ body: question({ answers: [answer()] }) }),
    "POST /questions/1/best-answer": () => ({ body: question({ status: "answered", answers: [answer({ is_best: true })] }) }),
  });
  renderAt("/questions/1");
  fireEvent.click(await screen.findByRole("button", { name: "Pick as best answer" }));
  expect(await screen.findByRole("article", { name: "Best answer" })).toBeInTheDocument();
  expect(screen.getByText(/Answered/)).toBeInTheDocument();
});

test("someone else doesn't see the best-answer button but can answer", async () => {
  logInAs("bob");
  let answered = false;
  const calls = mockApi({
    ...meRoute(),
    "GET /questions/1": () => ({ body: question({ answers: answered ? [answer({ body: "Sit Saquon." })] : [] }) }),
    "POST /questions/1/answers": () => {
      answered = true;
      return { status: 201, body: answer({ body: "Sit Saquon." }) };
    },
  });
  renderAt("/questions/1");
  expect(await screen.findByLabelText("Your answer")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Pick as best answer" })).not.toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Your answer"), { target: { value: "Sit Saquon." } });
  fireEvent.click(screen.getByRole("button", { name: "Post answer" }));
  expect(await screen.findByText("Sit Saquon.")).toBeInTheDocument();
  expect(calls.find((c) => c.method === "POST")?.body).toEqual({ body: "Sit Saquon." });
});

test("a missing question says so", async () => {
  mockApi({ ...meRoute() });
  renderAt("/questions/999");
  expect(await screen.findByText(/doesn't exist or was deleted/)).toBeInTheDocument();
});
