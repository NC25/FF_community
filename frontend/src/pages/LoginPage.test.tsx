import { fireEvent, screen } from "@testing-library/react";
import { alice, bob, mockApi, meRoute, renderAt } from "../test/utils";

test("picking a user logs in and returns to where you were going", async () => {
  mockApi({
    ...meRoute(),
    "GET /auth/dev-users": () => ({ body: [alice, bob] }),
  });
  renderAt("/login?next=/me");
  fireEvent.click(await screen.findByRole("button", { name: /alice/ }));
  expect(await screen.findByRole("heading", { name: "alice" })).toBeInTheDocument(); // the profile page
  expect(screen.getByText("40", { selector: ".big-number" })).toBeInTheDocument();
  expect(localStorage.getItem("ff_dev_user")).toBe("alice");
});

test("asking while logged out sends you to log in first", async () => {
  mockApi({ ...meRoute(), "GET /auth/dev-users": () => ({ body: [alice] }) });
  renderAt("/ask");
  expect(await screen.findByRole("heading", { name: "Log in" })).toBeInTheDocument();
});

test("a stale login is cleared", async () => {
  localStorage.setItem("ff_dev_user", "ghost");
  mockApi({ ...meRoute(), "GET /feed": () => ({ body: { items: [], next_cursor: null } }) });
  renderAt("/");
  expect(await screen.findByRole("link", { name: "Log in" })).toBeInTheDocument();
  expect(localStorage.getItem("ff_dev_user")).toBeNull();
});
