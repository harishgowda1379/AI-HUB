import { useEffect, useState } from "react";

type ValidationEventRecord = {
  event_type: string;
  source: string;
  timestamp: string;
  payload: Record<string, unknown>;
};

type ValidationSummary = {
  application_status: string;
  current_workflow: Record<string, unknown> | null;
  current_task: Record<string, unknown> | null;
  current_step: Record<string, unknown> | null;
  current_status: string | null;
  events_published: number;
  running_providers: Array<Record<string, unknown>>;
  execution_time_ms: number;
  mission_result: Record<string, unknown> | null;
  recent_events: ValidationEventRecord[];
};

type MissionStart = {
  workflow_id: string;
  instance_id: string;
  status: string;
  file_path: string;
};

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (!response.ok) {
    throw new Error(`Request failed with status ${response.status}`);
  }

  return (await response.json()) as T;
}

export function ValidationPage() {
  const [summary, setSummary] = useState<ValidationSummary | null>(null);
  const [mission, setMission] = useState<MissionStart | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const currentStepName =
    summary?.current_step && typeof summary.current_step === "object" && "name" in summary.current_step
      ? String((summary.current_step as { name?: unknown }).name ?? "Step in progress")
      : "No active step";

  const refreshSummary = async () => {
    try {
      const data = await requestJson<ValidationSummary>("/validation/summary");
      setSummary(data);
      setError(null);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to load summary");
    }
  };

  useEffect(() => {
    void refreshSummary();
  }, []);

  const startMission = async () => {
    setLoading(true);
    setError(null);

    try {
      const data = await requestJson<MissionStart>("/validation/notepad-demo/start", {
        method: "POST",
      });
      setMission(data);
      await refreshSummary();
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to start mission");
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="card validation-card">
      <div className="validation-header">
        <div>
          <p className="eyebrow">Validation</p>
          <h2>First End-to-End Mission</h2>
          <p>
            Start the Notepad demo mission and watch the live summary update through the existing backend.
          </p>
        </div>
        <button className="primary-button" type="button" onClick={startMission} disabled={loading}>
          {loading ? "Starting..." : "Start Notepad Demo"}
        </button>
      </div>

      {error ? <p className="error-text">{error}</p> : null}

      <div className="validation-grid">
        <article>
          <h3>Current Status</h3>
          <p>{summary?.current_status ?? summary?.application_status ?? "Unknown"}</p>
        </article>
        <article>
          <h3>Current Step</h3>
          <p>{currentStepName}</p>
        </article>
        <article>
          <h3>Events Published</h3>
          <p>{summary?.events_published ?? 0}</p>
        </article>
        <article>
          <h3>Execution Time</h3>
          <p>{summary ? `${summary.execution_time_ms.toFixed(2)} ms` : "0.00 ms"}</p>
        </article>
      </div>

      <div className="validation-sections">
        <section>
          <h3>Mission Result</h3>
          <pre>{JSON.stringify(summary?.mission_result ?? mission, null, 2)}</pre>
        </section>
        <section>
          <h3>Running Providers</h3>
          <pre>{JSON.stringify(summary?.running_providers ?? [], null, 2)}</pre>
        </section>
        <section>
          <h3>Recent Events</h3>
          <pre>{JSON.stringify(summary?.recent_events ?? [], null, 2)}</pre>
        </section>
      </div>
    </section>
  );
}
