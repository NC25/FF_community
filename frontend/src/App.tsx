import { useEffect, useState } from "react";
import { checkHealth } from "./api";

type Status = "checking" | "ok" | "down";

export default function App() {
  const [status, setStatus] = useState<Status>("checking");

  useEffect(() => {
    checkHealth().then((ok) => setStatus(ok ? "ok" : "down"));
  }, []);

  return (
    <main className="page">
      <h1>FF_community</h1>
      <p className="tagline">Fantasy football questions, answered by people who get your league.</p>
      <p role="status" className={`status status-${status}`}>
        {status === "checking" && "Checking the API…"}
        {status === "ok" && "API OK"}
        {status === "down" && "Can't reach the API. Is the backend running?"}
      </p>
    </main>
  );
}
