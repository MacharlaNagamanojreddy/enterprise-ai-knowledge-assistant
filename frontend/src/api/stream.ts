import { env } from "@/lib/env";
import { tokenStore } from "./client";
import type { SendMessageResponse } from "./types";

export interface StreamHandlers {
  onToken: (text: string) => void;
  onDone: (result: SendMessageResponse) => void;
  onError: (detail: string) => void;
}

/**
 * Ask a question and receive the answer as server-sent events. Uses fetch (not
 * EventSource) because it needs POST, an Authorization header and cancellation.
 * Abort `signal` to stop: the server then saves nothing.
 */
export async function streamAnswer(conversationId: string, content: string, h: StreamHandlers, signal: AbortSignal) {
  const res = await fetch(`${env.apiBaseUrl}/conversations/${conversationId}/messages/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${tokenStore.get() ?? ""}` },
    body: JSON.stringify({ content }),
    signal,
  });
  if (!res.ok || !res.body) {
    if (res.status === 401) {
      tokenStore.clear();
      window.dispatchEvent(new Event("lumen:unauthorized"));
    }
    const body = await res.json().catch(() => ({}));
    h.onError(typeof body.detail === "string" ? body.detail : `Request failed (${res.status})`);
    return;
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let sep: number;
    while ((sep = buffer.indexOf("\n\n")) !== -1) {
      const block = buffer.slice(0, sep);
      buffer = buffer.slice(sep + 2);
      const event = /^event: (.*)$/m.exec(block)?.[1];
      const raw = /^data: (.*)$/m.exec(block)?.[1];
      if (!event || raw === undefined) continue;
      const payload = JSON.parse(raw);
      if (event === "token") h.onToken(payload.text);
      else if (event === "done") h.onDone(payload);
      else if (event === "error") h.onError(payload.detail);
    }
  }
}
