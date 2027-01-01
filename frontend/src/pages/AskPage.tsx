import { useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { api, ApiError, type Player, type Question } from "../api";
import { useAuth } from "../auth";
import PlayerPicker from "../components/PlayerPicker";
import { ErrorMessage } from "../components/States";

const COMMON_TAGS = ["start-sit", "trade", "waivers", "dynasty", "superflex", "injury", "draft"];
const MAX_TAGS = 5;

export default function AskPage() {
  const { user, loading } = useAuth();
  const navigate = useNavigate();
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [players, setPlayers] = useState<Player[]>([]);
  const [tags, setTags] = useState<string[]>([]);
  const [touched, setTouched] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (loading) return null;
  if (!user) return <Navigate to="/login?next=/ask" replace />;

  const titleError = title.trim().length < 10 ? "Title needs at least 10 characters" : null;
  const bodyError = body.trim().length === 0 ? "Add some details" : null;

  function toggleTag(t: string) {
    setTags((prev) => (prev.includes(t) ? prev.filter((x) => x !== t) : prev.length < MAX_TAGS ? [...prev, t] : prev));
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setTouched(true);
    if (titleError || bodyError) return;
    setSubmitting(true);
    setError(null);
    try {
      const q = await api<Question>("/questions", {
        method: "POST",
        body: { title: title.trim(), body: body.trim(), tags, player_ids: players.map((p) => p.id) },
      });
      navigate(`/questions/${q.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't post your question");
      setSubmitting(false);
    }
  }

  return (
    <form className="form" onSubmit={submit} noValidate>
      <h1 className="page-title">Ask the community</h1>

      <label className="field">
        <span>Question</span>
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          maxLength={200}
          placeholder="Start Bijan or Saquon this week?"
          aria-invalid={touched && Boolean(titleError)}
        />
        {touched && titleError && <span className="field-error">{titleError}</span>}
      </label>

      <label className="field">
        <span>Details</span>
        <textarea
          value={body}
          onChange={(e) => setBody(e.target.value)}
          rows={5}
          maxLength={10000}
          placeholder="Scoring, matchups, what you're worried about…"
          aria-invalid={touched && Boolean(bodyError)}
        />
        {touched && bodyError && <span className="field-error">{bodyError}</span>}
      </label>

      <div className="field">
        <span>Players</span>
        <PlayerPicker value={players} onChange={setPlayers} />
      </div>

      <div className="field">
        <span>Tags</span>
        <div className="chips">
          {COMMON_TAGS.map((t) => (
            <button
              key={t}
              type="button"
              className={tags.includes(t) ? "tag-toggle tag-toggle-on" : "tag-toggle"}
              aria-pressed={tags.includes(t)}
              onClick={() => toggleTag(t)}
            >
              #{t}
            </button>
          ))}
        </div>
      </div>

      <p className="hint">Attaching one of your leagues comes next (Phase 4).</p>
      {error && <ErrorMessage message={error} />}
      <button type="submit" className="btn btn-primary btn-block" disabled={submitting}>
        {submitting ? "Posting…" : "Post question"}
      </button>
    </form>
  );
}
