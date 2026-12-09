import { GlassSelect } from "@/components/ui/GlassSelect";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { Library, MessageSquarePlus, PanelLeft, Sparkles } from "lucide-react";
import { chatApi, kbApi } from "@/api/endpoints";
import { getErrorMessage } from "@/api/client";
import type { Citation, Conversation, ConversationDetail, Message } from "@/api/types";
import { useAuth } from "@/auth/AuthContext";
import { useAsync } from "@/lib/useAsync";
import { useEscape, usePageTitle } from "@/lib/usePageTitle";
import { cn, timeAgo } from "@/lib/format";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import { useToast } from "@/components/ui/Toast";
import { AssistantMessage, StreamingMessage, UserMessage } from "@/components/chat/ChatMessage";
import { SourceViewer } from "@/components/chat/SourceViewer";
import { streamAnswer } from "@/api/stream";
import { Composer } from "@/components/chat/Composer";

const SUGGESTIONS = [
  "Summarize the key policies in these documents",
  "How many days of annual leave do employees get?",
  "What are the rules for expense claims?",
  "What does the remote work policy allow?",
];

function ConversationList({ items, activeId, onNew }: { items?: Conversation[]; activeId?: string; onNew: () => void }) {
  return (
    <div className="flex h-full flex-col">
      <div className="p-3">
        <Button className="w-full" icon={<MessageSquarePlus size={16} />} onClick={onNew}>New chat</Button>
      </div>
      <div className="flex-1 overflow-y-auto px-2 pb-3 scroll-thin">
        <p className="px-2 pb-1.5 pt-1 text-[11px] font-semibold uppercase tracking-wider text-slate-500">Recent</p>
        {!items ? <div className="flex justify-center p-6"><Spinner /></div>
          : items.length === 0 ? <p className="px-2 text-sm text-slate-500">No conversations yet.</p>
          : items.map((c) => (
            <Link key={c.id} to={`/chat/${c.id}`}
              className={cn("block rounded-lg px-3 py-2 transition-colors", c.id === activeId ? "bg-white shadow-sm ring-1 ring-slate-200" : "hover:bg-slate-100")}>
              <p className={cn("line-clamp-2 text-sm", c.id === activeId ? "font-medium text-slate-900" : "text-slate-700")}>{c.title}</p>
              <p className="mt-0.5 truncate text-xs text-slate-500">{timeAgo(c.updated_at)}{c.knowledge_base_name && ` · ${c.knowledge_base_name}`}</p>
            </Link>
          ))}
      </div>
    </div>
  );
}

export function ChatPage() {
  const { conversationId } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const { user } = useAuth();
  const list = useAsync(chatApi.list);
  const kbs = useAsync(kbApi.list);
  const [conv, setConv] = useState<ConversationDetail>();
  const [loadingConv, setLoadingConv] = useState(false);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState<string>();
  const [streamText, setStreamText] = useState("");
  const [source, setSource] = useState<Citation | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const location = useLocation();
  const askedRef = useRef<string | null>(null);
  useEffect(() => () => abortRef.current?.abort(), []);
  const [scope, setScope] = useState("");
  const [showList, setShowList] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);
  useEscape(showList, () => setShowList(false));

  useEffect(() => {
    setShowList(false);
    if (!conversationId) { setConv(undefined); return; }
    if (conv?.id === conversationId) return;
    setLoadingConv(true);
    chatApi.get(conversationId)
      .then(setConv)
      .catch((e) => { toast.error(getErrorMessage(e)); navigate("/chat", { replace: true }); })
      .finally(() => setLoadingConv(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [conversationId]);

  useEffect(() => { bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [conv?.messages.length, pending, streamText.length > 0]);

  const readyKbs = useMemo(() => (kbs.data ?? []).filter((k) => k.document_count > 0), [kbs.data]);

  const send = async (text = draft) => {
    const content = text.trim();
    if (!content || pending) return;
    setPending(content); setDraft(""); setStreamText("");
    const controller = new AbortController();
    abortRef.current = controller;
    let created: string | null = null; // a conversation made just for this question
    let completed = false;
    try {
      let target = conv;
      if (!target) {
        const fresh = await chatApi.create(scope || null);
        created = fresh.id;
        target = { ...fresh, messages: [] };
        setConv(target);
      }
      const base = target;
      await streamAnswer(base.id, content, {
        onToken: (t) => setStreamText((s) => s + t),
        onDone: (res) => {
          completed = true;
          const next: ConversationDetail = {
            ...res.conversation,
            messages: [...base.messages, res.user_message, res.assistant_message] as Message[],
          };
          setConv(next);
          if (!conversationId) navigate(`/chat/${next.id}`, { replace: true });
          list.reload(true);
        },
        onError: (detail) => { setDraft(content); toast.error(detail); },
      }, controller.signal);
    } catch (e) {
      if ((e as Error).name === "AbortError") {
        setDraft(content);
        toast.info("Stopped. Nothing was saved, so you can edit and ask again.");
      } else {
        setDraft(content);
        toast.error(getErrorMessage(e));
      }
    } finally {
      // Don't leave an empty "New conversation" behind when the first answer never arrived.
      if (created && !completed) {
        chatApi.remove(created).catch(() => {});
        setConv(undefined);
        list.reload(true);
      }
      abortRef.current = null;
      setPending(undefined);
      setStreamText("");
    }
  };

  const stop = () => abortRef.current?.abort();

  // A question handed over from the command palette (⌘K → "Ask AI").
  useEffect(() => {
    const ask = (location.state as { ask?: string } | null)?.ask;
    if (!ask || askedRef.current === location.key || conversationId) return;
    askedRef.current = location.key;
    navigate(location.pathname, { replace: true, state: null });
    setConv(undefined);
    void send(ask);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.key]);
  const updateMessage = (m: Message) =>
    setConv((c) => c && { ...c, messages: c.messages.map((x) => (x.id === m.id ? { ...x, ...m } : x)) });

  const newChat = () => { setConv(undefined); navigate("/chat"); };
  const name = user?.full_name ?? "You";
  usePageTitle(conv?.title ?? "AI Chat");
  const isEmpty = !conv || conv.messages.length === 0;

  return (
    <div className="flex h-full">
      <aside className={cn("w-72 shrink-0 border-r border-slate-200 bg-slate-50 lg:bg-slate-50/80",
        showList ? "fixed inset-y-0 left-0 z-50 shadow-xl lg:static lg:z-auto lg:shadow-none" : "hidden lg:block")}>
        <ConversationList items={list.data} activeId={conv?.id} onNew={newChat} />
      </aside>
      {showList && <div className="fixed inset-0 z-40 bg-ink/50 lg:hidden" onClick={() => setShowList(false)} />}

      <section className="flex min-w-0 flex-1 flex-col bg-white">
        <header className="flex h-14 shrink-0 items-center gap-3 border-b border-slate-200 px-4">
          <button className="flex h-10 w-10 items-center justify-center rounded-md text-slate-500 hover:bg-slate-100 lg:hidden" aria-label="Show conversations" onClick={() => setShowList(true)}><PanelLeft size={18} /></button>
          <h1 className="min-w-0 flex-1 truncate text-sm font-semibold text-slate-900">{conv?.title ?? "New conversation"}</h1>
          <span className="inline-flex shrink-0 items-center gap-1.5 rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600">
            <Library size={13} />
            {conv ? (conv.knowledge_base_name ?? (conv.knowledge_base_id ? "Deleted knowledge base" : "All knowledge bases"))
              : (readyKbs.find((k) => k.id === scope)?.name ?? "All knowledge bases")}
          </span>
        </header>

        <div className="flex-1 overflow-y-auto scroll-thin">
          {loadingConv ? <div className="flex h-full items-center justify-center"><Spinner size={24} /></div>
            : isEmpty && !pending ? (
              <div className="mx-auto flex h-full max-w-2xl flex-col justify-center px-6 py-10">
                <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-500 to-brand-700 text-white shadow-md"><Sparkles size={22} /></div>
                <h2 className="mt-5 text-2xl font-semibold tracking-tight text-slate-900">What would you like to know?</h2>
                <p className="mt-1.5 text-sm text-slate-500">Answers come only from your uploaded documents, with a source for every claim.</p>

                {!conv && (
                  kbs.data && readyKbs.length === 0 ? (
                    <div className="mt-6 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
                      You don't have any processed documents yet. <Link to="/knowledge-bases" className="font-medium underline">Upload some</Link> to start asking questions.
                    </div>
                  ) : (
                    <label className="mt-6 block max-w-xs">
                      <span className="mb-1.5 block text-xs font-medium text-slate-500">Search in</span>
                      <GlassSelect value={scope} onChange={setScope} label="Search in" className="w-full"
                        options={[{ value: "", label: "All knowledge bases" }, ...readyKbs.map((k) => ({ value: k.id, label: k.name }))]} />
                    </label>
                  )
                )}

                <div className="mt-6 grid gap-2 sm:grid-cols-2">
                  {SUGGESTIONS.map((s) => (
                    <button key={s} onClick={() => send(s)} disabled={readyKbs.length === 0 && !conv}
                      className="rounded-xl border border-slate-200 bg-white px-4 py-3 text-left text-sm text-slate-700 transition-colors hover:border-brand-300 hover:bg-brand-50/50 disabled:opacity-50">
                      {s}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="mx-auto max-w-3xl space-y-8 px-4 py-8 sm:px-6">
                {conv?.messages.map((m) => m.role === "user" ? <UserMessage key={m.id} m={m} name={name} />
                  : <AssistantMessage key={m.id} m={m} onChange={updateMessage} onOpenSource={setSource} />)}
                {pending && <><UserMessage m={{ content: pending }} name={name} /><StreamingMessage text={streamText} /></>}
                <div ref={bottom} />
              </div>
            )}
        </div>

        <div className="shrink-0 border-t border-slate-100 bg-white px-4 pb-4 pt-3">
          <div className="mx-auto max-w-3xl">
            <Composer value={draft} onChange={setDraft} onSend={() => send()} disabled={!!pending || loadingConv}
              streaming={!!pending} onStop={stop} />
            <p className="mt-2 text-center text-xs text-slate-500"><span className="hidden md:inline">Enter to send · Shift+Enter for a new line · </span>Answers come from your documents and may still contain mistakes.</p>
          </div>
        </div>
      </section>
      <SourceViewer citation={source} onClose={() => setSource(null)} />
    </div>
  );
}
