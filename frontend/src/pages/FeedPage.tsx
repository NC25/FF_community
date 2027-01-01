import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, ApiError, type FeedPage as Page, type QuestionSummary } from "../api";
import QuestionCard from "../components/QuestionCard";
import { ErrorMessage, Loading } from "../components/States";

const TABS = [
  { key: "recent", label: "Recent" },
  { key: "unanswered", label: "Unanswered" },
] as const;

export default function FeedPage() {
  const [params, setParams] = useSearchParams();
  const filter = params.get("filter") === "unanswered" ? "unanswered" : "recent";
  const [items, setItems] = useState<QuestionSummary[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const page = await api<Page>(`/feed?filter=${filter}`);
      setItems(page.items);
      setCursor(page.next_cursor);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't load questions");
    } finally {
      setLoading(false);
    }
  }, [filter]);

  useEffect(() => {
    load();
  }, [load]);

  async function loadMore() {
    if (!cursor) return;
    setLoadingMore(true);
    try {
      const page = await api<Page>(`/feed?filter=${filter}&cursor=${encodeURIComponent(cursor)}`);
      setItems((prev) => [...prev, ...page.items]);
      setCursor(page.next_cursor);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't load more");
    } finally {
      setLoadingMore(false);
    }
  }

  return (
    <>
      <h1 className="page-title">Questions</h1>
      <div className="tabs" role="tablist">
        {TABS.map((t) => (
          <button
            key={t.key}
            type="button"
            role="tab"
            aria-selected={filter === t.key}
            className={filter === t.key ? "tab tab-on" : "tab"}
            onClick={() => setParams(t.key === "recent" ? {} : { filter: t.key })}
          >
            {t.label}
          </button>
        ))}
      </div>

      {loading ? (
        <Loading />
      ) : error && items.length === 0 ? (
        <ErrorMessage message={error} onRetry={load} />
      ) : items.length === 0 ? (
        <div className="empty">
          <p>{filter === "unanswered" ? "Every question has an answer. Nice work, everyone!" : "No questions yet."}</p>
          <Link to="/ask" className="btn btn-primary">
            Ask the first one
          </Link>
        </div>
      ) : (
        <>
          {items.map((q) => (
            <QuestionCard key={q.id} q={q} />
          ))}
          {error && <ErrorMessage message={error} />}
          {cursor && (
            <button type="button" className="btn btn-block" onClick={loadMore} disabled={loadingMore}>
              {loadingMore ? "Loading…" : "Load more"}
            </button>
          )}
        </>
      )}
    </>
  );
}
