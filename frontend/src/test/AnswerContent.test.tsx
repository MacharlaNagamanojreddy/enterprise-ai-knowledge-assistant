import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AnswerContent } from "@/components/chat/AnswerContent";

describe("AnswerContent", () => {
  it("renders citation markers as buttons that report their number", async () => {
    const onCite = vi.fn();
    render(<AnswerContent text="Leave is 25 days [1]. Sick leave is 10 days [2]." onCite={onCite} citationNumbers={[1, 2]} />);
    await userEvent.click(screen.getByRole("button", { name: "Show source 2" }));
    expect(onCite).toHaveBeenCalledWith(2);
    expect(screen.getAllByRole("button")).toHaveLength(2);
  });

  it("drops markers that have no matching citation", () => {
    render(<AnswerContent text="Claim [1] and [7]." citationNumbers={[1]} />);
    expect(screen.queryByRole("button", { name: "Show source 7" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Show source 1" })).toBeInTheDocument();
  });

  it("renders bullet and numbered lists, bold and paragraphs", () => {
    const { container } = render(
      <AnswerContent text={"Intro **important** text.\n\n- first\n- second\n\n1. one\n2. two"} />,
    );
    expect(container.querySelector("strong")).toHaveTextContent("important");
    expect(container.querySelectorAll("ul li")).toHaveLength(2);
    expect(container.querySelectorAll("ol li")).toHaveLength(2);
  });

  it("never injects HTML from model output", () => {
    const { container } = render(<AnswerContent text={'<img src=x onerror="alert(1)"> hi'} />);
    expect(container.querySelector("img")).toBeNull();
    expect(container).toHaveTextContent('<img src=x onerror="alert(1)"> hi');
  });
});
