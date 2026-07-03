import { render, screen } from "@testing-library/react";
import { BrowserRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";

import App from "../App";

describe("App", () => {
  it("renders the foundation shell", () => {
    render(
      <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <App />
      </BrowserRouter>,
    );

    expect(screen.getByText("AI Hub Agent")).toBeInTheDocument();
    expect(screen.getByText("Project foundation is ready")).toBeInTheDocument();
  });
});
