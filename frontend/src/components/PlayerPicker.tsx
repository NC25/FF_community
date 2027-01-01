import { useEffect, useState } from "react";
import { api, type Player } from "../api";
import PlayerChip from "./PlayerChip";

const MAX_PLAYERS = 10;

/** Search NFL players and tag them in a question. */
export default function PlayerPicker({ value, onChange }: { value: Player[]; onChange: (players: Player[]) => void }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Player[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const q = query.trim();
    if (q.length < 2) {
      setResults([]);
      return;
    }
    let cancelled = false;
    const timer = setTimeout(() => {
      // wait until typing pauses, so we don't search on every keystroke
      api<Player[]>(`/players/search?q=${encodeURIComponent(q)}`)
        .then((r) => !cancelled && (setResults(r), setError(null)))
        .catch(() => !cancelled && setError("Player search isn't working right now"));
    }, 250);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [query]);

  function add(p: Player) {
    if (!value.some((x) => x.id === p.id) && value.length < MAX_PLAYERS) onChange([...value, p]);
    setQuery("");
    setResults([]);
  }

  return (
    <div className="player-picker">
      {value.length > 0 && (
        <div className="chips">
          {value.map((p) => (
            <PlayerChip key={p.id} player={p} onRemove={() => onChange(value.filter((x) => x.id !== p.id))} />
          ))}
        </div>
      )}
      {value.length < MAX_PLAYERS && (
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search players, e.g. Bijan"
          aria-label="Search players"
          autoComplete="off"
        />
      )}
      {error && <p className="field-error">{error}</p>}
      {results.length > 0 && (
        <ul className="results" role="listbox" aria-label="Player results">
          {results.map((p) => (
            <li key={p.id}>
              <button type="button" role="option" aria-selected={false} onClick={() => add(p)}>
                <strong>{p.full_name}</strong>{" "}
                <span className="muted">
                  {p.position} · {p.team ?? "Free agent"}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
