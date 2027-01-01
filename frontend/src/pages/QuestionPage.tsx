import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError, type Answer, type Comment, type Question } from "../api";
import { useAuth } from "../auth";
import PlayerChip from "../components/PlayerChip";
import { ErrorMessage, Loading } from "../components/States";
import VoteButtons from "../components/VoteButtons";
import { SCORING_LABELS, timeAgo } from "../time";

export default function QuestionPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const [q, setQ] = useState<Question | null>(null);
  const [error, setError] = useState<{ status: number; message: string } | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setQ(await api<Question>(`/questions/${id}`));
    } catch (e) {
      setError(e instanceof ApiError ? { status: e.status, message: e.message } : { status: 0, message: "Couldn't load" });
    }
  }, [id]);

  useEffect(() => {
    load();
  }, [load, user?.id]); // reload after logging in, to show your votes

  if (error?.status === 404) {
    return (
      <div className="empty">
        <p>This question doesn't exist or was deleted.</p>
        <Link to="/">Back to questions</Link>
      </div>
    );
  }
  if (error) return <ErrorMessage message={error.message} onRetry={load} />;
  if (!q) return <Loading rows={2} />;

  const isAsker = user?.id === q.author.id;
  const voteBlock = (authorId: number) =>
    !user ? "Log in to vote" : user.id === authorId ? "You can't vote on your own post" : undefined;

  async function pickBest(answerId: number | null) {
    try {
      setQ(await api<Question>(`/questions/${q!.id}/best-answer`, { method: "POST", body: { answer_id: answerId } }));
    } catch (e) {
      setError({ status: 0, message: e instanceof ApiError ? e.message : "Couldn't update the best answer" });
    }
  }

  return (
    <>
      <p className="back">
        <Link to="/">← Questions</Link>
      </p>
      <article className="card question-full" key={`q-${q.id}-${user?.id ?? 0}`}>
        <div className="post">
          <VoteButtons targetType="question" targetId={q.id} score={q.score} myVote={q.my_vote} disabledReason={voteBlock(q.author.id)} />
          <div className="post-main">
            <h1 className="question-title">{q.title}</h1>
            <p className="muted">
              {q.author.username} · {timeAgo(q.created_at)}
              {q.status === "answered" && <span className="badge-answered"> ✓ Answered</span>}
            </p>
            {q.players.length > 0 && (
              <div className="chips">
                {q.players.map((p) => (
                  <PlayerChip key={p.id} player={p} />
                ))}
              </div>
            )}
            <p className="body-text">{q.body}</p>
            {q.tags.length > 0 && (
              <div className="meta">
                {q.tags.map((t) => (
                  <span key={t} className="tag">
                    #{t}
                  </span>
                ))}
              </div>
            )}
            {q.context && <ContextBox context={q.context} />}
          </div>
        </div>
      </article>

      <h2 className="section-title">
        {q.answers.length} {q.answers.length === 1 ? "answer" : "answers"}
      </h2>
      {q.answers.map((a) => (
        <AnswerView
          key={`${a.id}-${a.is_best}-${user?.id ?? 0}`}
          answer={a}
          canPickBest={isAsker}
          onPickBest={() => pickBest(a.is_best ? null : a.id)}
          voteBlock={voteBlock(a.author.id)}
          loggedIn={Boolean(user)}
        />
      ))}

      {user ? (
        <AnswerForm questionId={q.id} onPosted={load} />
      ) : (
        <p className="empty">
          <Link to={`/login?next=/questions/${q.id}`}>Log in</Link> to answer.
        </p>
      )}
    </>
  );
}

function ContextBox({ context }: { context: NonNullable<Question["context"]> }) {
  const { league, record, roster, team_name } = context;
  return (
    <details className="context-box">
      <summary>
        <strong>{league.name}</strong> · {SCORING_LABELS[league.scoring_format] ?? league.scoring_format} · {record.wins}-
        {record.losses}
        {record.ties ? `-${record.ties}` : ""}
      </summary>
      {team_name && <p className="muted">{team_name}</p>}
      <ul className="roster-list">
        {roster.map((p) => (
          <li key={p.id}>
            <span className="slot">{p.slot === "starter" ? "START" : p.slot.toUpperCase()}</span> {p.position} {p.name}
            {p.team && <span className="muted"> · {p.team}</span>}
          </li>
        ))}
      </ul>
    </details>
  );
}

function AnswerView({
  answer,
  canPickBest,
  onPickBest,
  voteBlock,
  loggedIn,
}: {
  answer: Answer;
  canPickBest: boolean;
  onPickBest: () => void;
  voteBlock?: string;
  loggedIn: boolean;
}) {
  const [comments, setComments] = useState<Comment[]>(answer.comments);
  return (
    <article className={answer.is_best ? "card answer best" : "card answer"} aria-label={answer.is_best ? "Best answer" : "Answer"}>
      {answer.is_best && <p className="best-label">✓ Best answer</p>}
      <div className="post">
        <VoteButtons targetType="answer" targetId={answer.id} score={answer.score} myVote={answer.my_vote} disabledReason={voteBlock} />
        <div className="post-main">
          <p className="body-text">{answer.body}</p>
          <p className="muted">
            {answer.author.username} ({answer.author.reputation}) · {timeAgo(answer.created_at)}
          </p>
          {canPickBest && (
            <button type="button" className="btn btn-small" onClick={onPickBest}>
              {answer.is_best ? "Remove best answer" : "Pick as best answer"}
            </button>
          )}
          {comments.length > 0 && (
            <ul className="comments">
              {comments.map((c) => (
                <li key={c.id}>
                  {c.body} <span className="muted">— {c.author.username}, {timeAgo(c.created_at)}</span>
                </li>
              ))}
            </ul>
          )}
          {loggedIn && <CommentForm answerId={answer.id} onPosted={(c) => setComments((prev) => [...prev, c])} />}
        </div>
      </div>
    </article>
  );
}

function AnswerForm({ questionId, onPosted }: { questionId: number; onPosted: () => void }) {
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!body.trim()) return setError("Write an answer first");
    setBusy(true);
    setError(null);
    try {
      await api(`/questions/${questionId}/answers`, { method: "POST", body: { body: body.trim() } });
      setBody("");
      onPosted();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't post your answer");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="form card" onSubmit={submit}>
      <label className="field">
        <span>Your answer</span>
        <textarea value={body} onChange={(e) => setBody(e.target.value)} rows={4} maxLength={10000} />
      </label>
      {error && <ErrorMessage message={error} />}
      <button type="submit" className="btn btn-primary" disabled={busy}>
        {busy ? "Posting…" : "Post answer"}
      </button>
    </form>
  );
}

function CommentForm({ answerId, onPosted }: { answerId: number; onPosted: (c: Comment) => void }) {
  const [open, setOpen] = useState(false);
  const [body, setBody] = useState("");
  const [error, setError] = useState<string | null>(null);

  if (!open) {
    return (
      <button type="button" className="link-button" onClick={() => setOpen(true)}>
        Add a comment
      </button>
    );
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!body.trim()) return;
    try {
      onPosted(await api<Comment>(`/answers/${answerId}/comments`, { method: "POST", body: { body: body.trim() } }));
      setBody("");
      setOpen(false);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't post your comment");
    }
  }

  return (
    <form className="comment-form" onSubmit={submit}>
      <input value={body} onChange={(e) => setBody(e.target.value)} maxLength={2000} aria-label="Comment" autoFocus />
      <button type="submit" className="btn btn-small">
        Comment
      </button>
      {error && <span className="field-error">{error}</span>}
    </form>
  );
}
