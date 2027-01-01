import type { Player } from "../api";

export default function PlayerChip({ player, onRemove }: { player: Player; onRemove?: () => void }) {
  return (
    <span className={`chip chip-${player.position.toLowerCase()}`}>
      <strong>{player.position}</strong> {player.full_name}
      {player.team && <span className="muted"> · {player.team}</span>}
      {player.injury_status && <span className="injury"> {player.injury_status}</span>}
      {onRemove && (
        <button type="button" className="chip-remove" onClick={onRemove} aria-label={`Remove ${player.full_name}`}>
          ×
        </button>
      )}
    </span>
  );
}
