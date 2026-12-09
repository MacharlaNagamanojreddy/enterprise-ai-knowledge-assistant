import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { streamAnswer } from "@/api/stream";
import { tokenStore } from "@/api/client";
import type { Message, User } from "@/api/types";

// ---------- SSE parsing ----------

function sseResponse(chunks: string[], status = 200) {
  const enc = new TextEncoder();
  const body = new ReadableStream({
    start(c) { chunks.forEach((x) => c.enqueue(enc.encode(x))); c.close(); },
  });
  return new Response(body, { status, headers: { "Content-Type": "text/event-stream" } });
}

describe("streamAnswer", () => {
  beforeEach(() => tokenStore.set("t"));

  it("parses tokens and done, even when events are split across network chunks", async () => {
    const done = { conversation: { id: "c" }, user_message: {}, assistant_message: { content: "Hi [1]." }, grounded: true, found: true };
    vi.stubGlobal("fetch", vi.fn(async () => sseResponse([
      'event: token\ndata: {"text": "Hel"}\n\nevent: tok',
      'en\ndata: {"text": "lo"}\n\n',
      `event: done\ndata: ${JSON.stringify(done)}\n\n`,
    ])));
    const tokens: string[] = [];
    const onDone = vi.fn();
    await streamAnswer("c", "q", { onToken: (t) => tokens.push(t), onDone, onError: vi.fn() }, new AbortController().signal);
    expect(tokens.join("")).toBe("Hello");
    expect(onDone).toHaveBeenCalledWith(done);
    const [, init] = (fetch as unknown as ReturnType<typeof vi.fn>).mock.calls[0]!;
    expect(init.headers.Authorization).toBe("Bearer t");
  });

  it("reports server errors and HTTP failures", async () => {
    const onError = vi.fn();
    vi.stubGlobal("fetch", vi.fn(async () => sseResponse(['event: error\ndata: {"detail": "Quota exceeded"}\n\n'])));
    await streamAnswer("c", "q", { onToken: vi.fn(), onDone: vi.fn(), onError }, new AbortController().signal);
    expect(onError).toHaveBeenCalledWith("Quota exceeded");

    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ detail: "Conversation not found" }), { status: 404 })));
    await streamAnswer("c", "q", { onToken: vi.fn(), onDone: vi.fn(), onError }, new AbortController().signal);
    expect(onError).toHaveBeenLastCalledWith("Conversation not found");
  });
});

// ---------- command palette ----------

const viewer: User = { id: "u", email: "v@x.com", full_name: "Vera", is_active: true, role: "viewer", permissions: ["view_content", "chat"], created_at: "" };
vi.mock("@/auth/AuthContext", () => ({ useAuth: () => ({ user: currentUser }) }));
let currentUser: User = viewer;
vi.mock("@/api/endpoints", () => ({
  kbApi: { list: vi.fn(async () => [{ id: "k1", name: "HR Policies", description: null, document_count: 2, created_by: null, created_at: "", updated_at: "" }]) },
  documentApi: { list: vi.fn(async () => []), source: vi.fn() },
  chatApi: { list: vi.fn(async () => []), feedback: vi.fn(async (id: string, value: number | null) => ({ id, feedback: value })) },
}));

import { CommandPalette } from "@/components/CommandPalette";
import { ThemeProvider } from "@/lib/theme";
import { ToastProvider } from "@/components/ui/Toast";
import { AssistantMessage } from "@/components/chat/ChatMessage";
import { chatApi } from "@/api/endpoints";

function Where() { const l = useLocation(); return <p data-testid="where">{l.pathname}|{JSON.stringify(l.state)}</p>; }

function renderPalette() {
  return render(
    <ThemeProvider><MemoryRouter><CommandPalette open onClose={() => {}} />
      <Routes><Route path="*" element={<Where />} /></Routes></MemoryRouter></ThemeProvider>,
  );
}

describe("CommandPalette", () => {
  it("only lists pages the role may open", async () => {
    currentUser = viewer;
    renderPalette();
    expect(screen.getByRole("option", { name: /Dashboard/ })).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: /Insights/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("option", { name: /Audit log/ })).not.toBeInTheDocument();
  });

  it("finds knowledge bases and hands a question to the chat", async () => {
    currentUser = { ...viewer, role: "admin", permissions: [...viewer.permissions, "view_insights", "manage_users"] };
    const user = userEvent.setup();
    renderPalette();
    expect(screen.getByRole("option", { name: /Audit log/ })).toBeInTheDocument();
    await user.type(screen.getByRole("combobox"), "hr pol");
    await waitFor(() => expect(screen.getByRole("option", { name: /HR Policies/ })).toBeInTheDocument());
    await user.keyboard("{Enter}"); // first item: Ask AI
    expect(screen.getByTestId("where").textContent).toBe('/chat|{"ask":"hr pol"}');
  });
});

// ---------- answer actions ----------

const answer: Message = {
  id: "m1", role: "assistant", content: "25 days [1].", created_at: "", latency_ms: 1234, feedback: null,
  citations: [{ number: 1, document_id: "d", document_name: "handbook.pdf", chunk_id: "c", chunk_index: 0, page_start: 2, page_end: 2, excerpt: "25 days.", score: 0.7 }],
};

describe("AssistantMessage actions", () => {
  it("sends feedback, shows latency and opens the cited source", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    const onOpenSource = vi.fn();
    render(<ToastProvider><AssistantMessage m={answer} onChange={onChange} onOpenSource={onOpenSource} /></ToastProvider>);
    expect(screen.getByText("Answered in 1.2s")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Helpful" }));
    expect(chatApi.feedback).toHaveBeenCalledWith("m1", 1, undefined);
    expect(onChange).toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: /handbook\.pdf/ }));
    expect(onOpenSource).toHaveBeenCalledWith(answer.citations[0]);
  });

  it("asks for an optional comment after a thumbs-down", async () => {
    const user = userEvent.setup();
    render(<ToastProvider><AssistantMessage m={answer} onChange={vi.fn()} /></ToastProvider>);
    await user.click(screen.getByRole("button", { name: "Not helpful" }));
    await user.type(screen.getByRole("textbox", { name: "Feedback comment" }), "Wrong number");
    await user.click(screen.getByRole("button", { name: "Send" }));
    expect(chatApi.feedback).toHaveBeenLastCalledWith("m1", -1, "Wrong number");
  });
});

// ---------- source highlight ----------
import { Highlighted } from "@/components/chat/SourceViewer";

describe("source highlight", () => {
  it("highlights whole words across line breaks and stops at a word boundary", () => {
    const passage = "Booking rules.\n\nAccommodation Hotel stays are reimbursed up to 180 USD per night in\nstandard cities and 250 USD in high-cost cities such as London.";
    const excerpt = "…Accommodation Hotel stays are reimbursed up to 180 USD per night in standard cities and 250 USD in high-cost cities suc…";
    const { container } = render(<p><Highlighted text={passage} excerpt={excerpt} /></p>);
    const mark = container.querySelector("mark")!;
    expect(mark.textContent?.startsWith("Accommodation Hotel")).toBe(true);
    expect(mark.textContent?.endsWith("high-cost cities")).toBe(true); // not "suc"
  });
});
