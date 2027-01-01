/** Talking to the FF_community backend. The address comes from frontend/.env (VITE_API_URL). */

export const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const USER_KEY = "ff_dev_user";

// ---------- types (match backend/app/schemas.py) ----------

export interface User {
  id: number;
  username: string;
  reputation: number;
}

export interface Player {
  id: string;
  full_name: string;
  position: string;
  team: string | null;
  injury_status?: string | null;
}

export interface Comment {
  id: number;
  author: User;
  body: string;
  created_at: string;
}

export interface Answer {
  id: number;
  author: User;
  body: string;
  score: number;
  is_best: boolean;
  my_vote: number;
  created_at: string;
  comments: Comment[];
}

export interface QuestionSummary {
  id: number;
  author: User;
  title: string;
  tags: string[];
  players: Player[];
  status: "open" | "answered";
  score: number;
  answer_count: number;
  league_name: string | null;
  scoring_format: string | null;
  created_at: string;
}

export interface LeagueContext {
  league: { name: string; platform: string; season: number; scoring_format: string; settings: Record<string, unknown> };
  team_name: string | null;
  record: { wins: number; losses: number; ties: number };
  roster: { id: string; name: string; position: string; team: string | null; slot: string }[];
}

export interface Question extends QuestionSummary {
  body: string;
  context: LeagueContext | null;
  my_vote: number;
  answers: Answer[];
}

export interface FeedPage {
  items: QuestionSummary[];
  next_cursor: string | null;
}

export interface VoteResult {
  target_type: "question" | "answer";
  target_id: number;
  value: number;
  score: number;
}

// ---------- dev login (PLAN.md Phase 2: the X-Dev-User header; Cognito in Phase 7) ----------

export function getStoredUser(): string | null {
  return localStorage.getItem(USER_KEY);
}

export function setStoredUser(username: string | null) {
  if (username) localStorage.setItem(USER_KEY, username);
  else localStorage.removeItem(USER_KEY);
}

// ---------- requests ----------

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

function errorMessage(status: number, body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((d) => (d as { msg?: string }).msg ?? "Invalid input").join("; ");
  return `Something went wrong (${status})`;
}

export async function api<T>(path: string, options: { method?: string; body?: unknown } = {}): Promise<T> {
  const headers: Record<string, string> = {};
  const user = getStoredUser();
  if (user) headers["X-Dev-User"] = user;
  if (options.body !== undefined) headers["Content-Type"] = "application/json";

  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      method: options.method ?? "GET",
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiError(0, "Can't reach the server. Is the backend running?");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, errorMessage(res.status, data));
  return data as T;
}
