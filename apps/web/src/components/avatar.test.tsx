import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Avatar, AvatarsProvider } from "./avatar";

describe("Avatar", () => {
  it("draws initials for somebody without a picture", () => {
    const { container } = render(
      <AvatarsProvider versions={{ "u-olga": 3 }}>
        <Avatar name="Анна Петрова" userId="u-anna" />
      </AvatarsProvider>,
    );

    expect(container).toHaveTextContent("АП");
    expect(container.querySelector("img")).toBeNull();
  });

  it("shows the person's own picture, addressed by its version", () => {
    const { container } = render(
      <AvatarsProvider versions={{ "u-olga": 3 }}>
        <Avatar name="Ольга Смирнова" userId="u-olga" />
      </AvatarsProvider>,
    );

    expect(container.querySelector("img")?.getAttribute("src")).toBe(
      "/api/v1/users/u-olga/avatar?v=3",
    );
  });

  it("falls back to initials where nobody said who has pictures", () => {
    const { container } = render(<Avatar name="Ольга Смирнова" userId="u-olga" />);

    expect(container).toHaveTextContent("ОС");
  });
});
