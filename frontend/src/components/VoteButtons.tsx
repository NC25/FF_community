import { useState } from "react";
import { api, ApiError, type VoteResult } from "../api";

interface Props {
  targetType: "question" | "answer";
  targetId: number;
  score: number;
  myVote: number;
  disabledReason?: string; // e.g. "Log in to vote" or "You can't vote on your own post"
}

/** Up/down arrows. Clicking your current vote again removes it. */
export default function VoteButtons({ targetType, targetId, score, myVote, disabledReason }: Props) {
  const [state, setState] = useState({ score, myVote });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function vote(direction: 1 | -1) {
    const value = state.myVote === direction ? 0 : direction;
    setBusy(true);
    setError(null);
    try {
      const r = await api<VoteResult>("/votes", { method: "POST", body: { target_type: targetType, target_id: targetId, value } });
      setState({ score: r.score, myVote: r.value });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Vote failed");
    } finally {
      setBusy(false);
    }
  }

  const disabled = busy || Boolean(disabledReason);
  return (
    <div className="votes" title={disabledReason}>
      <button
        type="button"
        className={state.myVote === 1 ? "vote vote-on" : "vote"}
        onClick={() => vote(1)}
        disabled={disabled}
        aria-pressed={state.myVote === 1}
        aria-label={`Upvote ${targetType}`}
      >
        ▲
      </button>
      <span className="vote-score" aria-label={`${targetType} score`}>
        {state.score}
      </span>
      <button
        type="button"
        className={state.myVote === -1 ? "vote vote-on-down" : "vote"}
        onClick={() => vote(-1)}
        disabled={disabled}
        aria-pressed={state.myVote === -1}
        aria-label={`Downvote ${targetType}`}
      >
        ▼
      </button>
      {error && (
        <span role="alert" className="vote-error">
          {error}
        </span>
      )}
    </div>
  );
}
