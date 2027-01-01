import { Link } from "react-router-dom";
import type { QuestionSummary } from "../api";
import { SCORING_LABELS, timeAgo } from "../time";
import PlayerChip from "./PlayerChip";

export default function QuestionCard({ q }: { q: QuestionSummary }) {
  return (
    <article className="card question-card">
      <div className="card-stats">
        <span className={q.status === "answered" ? "stat stat-answered" : "stat"}>
          {q.answer_count} {q.answer_count === 1 ? "answer" : "answers"}
        </span>
        <span className="stat">
          {q.score} {Math.abs(q.score) === 1 ? "vote" : "votes"}
        </span>
      </div>
      <h2 className="card-title">
        <Link to={`/questions/${q.id}`}>{q.title}</Link>
      </h2>
      {q.players.length > 0 && (
        <div className="chips">
          {q.players.map((p) => (
            <PlayerChip key={p.id} player={p} />
          ))}
        </div>
      )}
      <div className="meta">
        {q.league_name && (
          <span className="league-pill">
            {q.league_name}
            {q.scoring_format && ` · ${SCORING_LABELS[q.scoring_format] ?? q.scoring_format}`}
          </span>
        )}
        {q.tags.map((t) => (
          <span key={t} className="tag">
            #{t}
          </span>
        ))}
        <span className="muted">
          {q.author.username} · {timeAgo(q.created_at)}
        </span>
      </div>
    </article>
  );
}
