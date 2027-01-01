import { timeAgo } from "./time";

test("timeAgo", () => {
  const now = new Date("2026-12-31T12:00:00Z");
  const ago = (s: number) => timeAgo(new Date(now.getTime() - s * 1000).toISOString(), now);
  expect(ago(10)).toBe("just now");
  expect(ago(5 * 60)).toBe("5m ago");
  expect(ago(3 * 3600)).toBe("3h ago");
  expect(ago(2 * 86400)).toBe("2d ago");
});
