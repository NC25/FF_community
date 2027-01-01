/** Talking to the FF_community backend. The address comes from frontend/.env (VITE_API_URL). */

export const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

/** True if the API answers /health with {"status": "ok"}; false if it's down or unreachable. */
export async function checkHealth(): Promise<boolean> {
  try {
    const res = await fetch(`${API_URL}/health`);
    if (!res.ok) return false;
    const body = await res.json();
    return body.status === "ok";
  } catch {
    return false; // network error: the backend isn't running
  }
}
