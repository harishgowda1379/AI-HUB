import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ValidationPage } from "../pages/ValidationPage";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("ValidationPage", () => {
  it("renders validation summary data and starts the mission", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/validation/summary")) {
        return new Response(
          JSON.stringify({
            application_status: "running",
            current_workflow: { workflow_name: "Notepad Demo" },
            current_task: { name: "Notepad Demo Mission" },
            current_step: { name: "Open Run dialog" },
            current_status: "RUNNING",
            events_published: 4,
            running_providers: [],
            execution_time_ms: 12.34,
            mission_result: null,
            recent_events: [],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }

      if (url.endsWith("/validation/notepad-demo/start") && init?.method === "POST") {
        return new Response(
          JSON.stringify({
            workflow_id: "00000000-0000-0000-0000-000000000001",
            instance_id: "00000000-0000-0000-0000-000000000002",
            status: "RUNNING",
            file_path: "C:/tmp/AIHubDemo.txt",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }

      return new Response(null, { status: 404 });
    });

    vi.stubGlobal("fetch", fetchMock);

    render(
      <MemoryRouter initialEntries={["/validation"]}>
        <ValidationPage />
      </MemoryRouter>,
    );

    await waitFor(() => expect(screen.getByText("RUNNING")).toBeInTheDocument());
    expect(screen.getByText("Events Published")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Start Notepad Demo" }));
    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("/validation/notepad-demo/start"),
        expect.objectContaining({ method: "POST" }),
      ),
    );
  });
});
