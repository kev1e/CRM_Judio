import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { EnvironmentBadge } from "./environment-badge";

afterEach(() => {
  vi.unstubAllEnvs();
});

describe("EnvironmentBadge", () => {
  it("marks a test installation", () => {
    vi.stubEnv("CRM_ENVIRONMENT_LABEL", "  Тестовая версия ");
    render(<EnvironmentBadge />);

    expect(screen.getByRole("note")).toHaveTextContent("Тестовая версия");
  });

  it("shows nothing on the real server, where no label is set", () => {
    vi.stubEnv("CRM_ENVIRONMENT_LABEL", "");
    const { container } = render(<EnvironmentBadge />);

    expect(container).toBeEmptyDOMElement();
  });
});
