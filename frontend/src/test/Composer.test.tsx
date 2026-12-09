import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Composer } from "@/components/chat/Composer";

function Harness({ onSend, disabled = false }: { onSend: () => void; disabled?: boolean }) {
  const [v, setV] = useState("");
  return <Composer value={v} onChange={setV} onSend={onSend} disabled={disabled} />;
}

describe("Composer", () => {
  it("sends on Enter but not on Shift+Enter", async () => {
    const onSend = vi.fn();
    render(<Harness onSend={onSend} />);
    const box = screen.getByRole("textbox", { name: "Ask a question" });
    await userEvent.type(box, "Line one{Shift>}{Enter}{/Shift}line two");
    expect(onSend).not.toHaveBeenCalled();
    expect(box).toHaveValue("Line one\nline two");
    await userEvent.type(box, "{Enter}");
    expect(onSend).toHaveBeenCalledTimes(1);
  });

  it("does not send blank input", async () => {
    const onSend = vi.fn();
    render(<Harness onSend={onSend} />);
    await userEvent.type(screen.getByRole("textbox"), "   {Enter}");
    expect(onSend).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
  });
});

describe("Composer stop button (regression)", () => {
  it("stopping never submits the form, even when it re-renders as Send mid-click", async () => {
    const onSend = vi.fn();
    function Streaming() {
      const [streaming, setStreaming] = useState(true);
      return <Composer value="Question" onChange={() => {}} onSend={onSend} streaming={streaming} onStop={() => setStreaming(false)} />;
    }
    render(<Streaming />);
    await userEvent.click(screen.getByRole("button", { name: "Stop generating" }));
    expect(screen.getByRole("button", { name: "Send" })).toBeInTheDocument();
    expect(onSend).not.toHaveBeenCalled();
  });
});
