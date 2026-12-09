import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { AssistantMessage } from "@/components/chat/ChatMessage";
import type { Message } from "@/api/types";

const base: Message = { id: "m1", role: "assistant", content: "", citations: [], created_at: new Date().toISOString() };
const citation = {
  number: 1, document_id: "d1", document_name: "handbook.pdf", chunk_id: "c1", chunk_index: 0,
  page_start: 4, page_end: 5, excerpt: "Employees receive 25 days.", score: 0.62,
};

describe("AssistantMessage", () => {
  it("shows source cards with document, pages, excerpt and match", () => {
    render(<AssistantMessage m={{ ...base, content: "25 days [1].", citations: [citation] }} />);
    expect(screen.getByText("handbook.pdf")).toBeInTheDocument();
    expect(screen.getByText("· pp. 4–5")).toBeInTheDocument();
    expect(screen.getByText("Employees receive 25 days.")).toBeInTheDocument();
    // Relevance is available on hover rather than shown as a "low" percentage.
    expect(screen.getByTitle("Source 1 · relevance 62%")).toBeInTheDocument();
    expect(screen.queryByText(/% match/)).not.toBeInTheDocument();
  });

  it("renders the not-found answer as an info card, not as a normal answer", () => {
    render(<AssistantMessage m={{ ...base, content: "I couldn't find information about this in your documents. Try rephrasing the question." }} />);
    expect(screen.getByText("No answer in your documents")).toBeInTheDocument();
    expect(screen.queryByText(/verify it before relying/i)).not.toBeInTheDocument();
  });

  it("warns when an answer has no supporting source", () => {
    render(<AssistantMessage m={{ ...base, content: "Some uncited claim." }} />);
    expect(screen.getByText(/verify it before relying on it/i)).toBeInTheDocument();
  });
});
