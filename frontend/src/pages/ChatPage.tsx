import { ArrowUp, Bot, Check, Copy, Database, MessageSquare, MessagesSquare, Plus, Trash2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Navigate, useNavigate, useParams, useSearchParams } from "react-router";

import { useChat, useKnowledgeBases } from "../api/queries";
import type { ChatResponse, ChatSource } from "../api/types";
import { Button } from "../components/ui/Button";
import { EmptyState, FileIcon, Spinner } from "../components/ui/misc";
import { type Turn, useConversations } from "../lib/conversations";
import { cn, errorMessage } from "../lib/utils";

const TOP_K = 6;

function CitationPill({ source, n }: { source?: ChatSource; n: number }) {
  return (
    <span className="group relative inline-block align-baseline">
      <span className="mx-0.5 inline-flex h-4 min-w-4 cursor-default items-center justify-center rounded bg-accent-soft px-1 text-[10px] font-semibold text-accent">
        {n}
      </span>
      {source && (
        <span className="invisible absolute bottom-full left-1/2 z-30 mb-2 w-80 -translate-x-1/2 rounded-lg border border-line bg-component p-3 text-xs opacity-0 shadow-xl transition-opacity group-hover:visible group-hover:opacity-100">
          <span className="mb-1.5 flex items-center gap-1.5 font-medium text-fg">
            <FileIcon filename={source.filename} className="size-3.5" />
            <span className="truncate">{source.filename}</span>
            {source.page != null && <span className="shrink-0 text-fg-subtle">· trang {source.page}</span>}
          </span>
          <span className="line-clamp-6 block leading-relaxed whitespace-pre-wrap text-fg-muted">
            {source.content}
          </span>
        </span>
      )}
    </span>
  );
}

/** Thay các trích dẫn [1] / [1, 2] trong câu trả lời bằng nhãn có thẻ hover. */
function AnswerText({ response }: { response: ChatResponse }) {
  const byN = new Map(response.sources.map((s) => [s.n, s]));
  const parts = response.answer.split(/(\[\d+(?:\s*,\s*\d+)*\])/g);
  return (
    <div className="leading-relaxed whitespace-pre-wrap">
      {parts.map((part, i) => {
        const m = /^\[(.+)\]$/.exec(part);
        if (i % 2 === 1 && m) {
          return m[1].split(",").map((s) => {
            const n = Number(s.trim());
            return <CitationPill key={`${i}-${n}`} n={n} source={byN.get(n)} />;
          });
        }
        return <span key={i}>{part}</span>;
      })}
    </div>
  );
}

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <Button
      variant="ghost"
      size="icon-sm"
      aria-label="Sao chép"
      onClick={() => {
        void navigator.clipboard.writeText(text).then(() => {
          setCopied(true);
          setTimeout(() => setCopied(false), 1500);
        });
      }}
    >
      {copied ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}
    </Button>
  );
}

function TurnView({ turn }: { turn: Turn }) {
  const cited = turn.response?.sources.filter((s) => s.cited) ?? [];
  return (
    <div className="space-y-6">
      <div className="flex justify-end">
        <div className="max-w-[80%] rounded-2xl bg-card-hover px-4 py-2.5 leading-relaxed whitespace-pre-wrap">
          {turn.question}
        </div>
      </div>

      <div className="flex gap-3">
        <div className="flex size-8 shrink-0 items-center justify-center rounded-full bg-accent-soft">
          <Bot className="size-4 text-accent" strokeWidth={1.75} />
        </div>
        <div className="max-w-[80%] min-w-0 pt-1">
          {turn.response ? (
            <>
              <AnswerText response={turn.response} />
              {cited.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {cited.map((s) => (
                    <span
                      key={s.chunk_id}
                      className="flex max-w-64 items-center gap-1.5 rounded-md border border-line px-2 py-1 text-xs text-fg-muted"
                    >
                      <span className="font-semibold text-accent">{s.n}</span>
                      <FileIcon filename={s.filename} className="size-3.5" />
                      <span className="truncate">{s.filename}</span>
                      {s.page != null && <span className="shrink-0 text-fg-subtle">tr. {s.page}</span>}
                    </span>
                  ))}
                </div>
              )}
              <div className="mt-1 -ml-1.5">
                <CopyButton text={turn.response.answer} />
              </div>
            </>
          ) : turn.error ? (
            <p className="text-danger">{turn.error}</p>
          ) : (
            <span className="flex items-center gap-2 text-fg-subtle">
              <Spinner />
              Đang trả lời…
            </span>
          )}
        </div>
      </div>
    </div>
  );
}

function ChatInput({ onSend, disabled }: { onSend: (q: string) => void; disabled: boolean }) {
  const [value, setValue] = useState("");
  const send = () => {
    const q = value.trim();
    if (!q || disabled) return;
    onSend(q);
    setValue("");
  };
  return (
    <div className="flex items-end gap-2 rounded-[28px] border border-line bg-card py-2 pr-2 pl-5 focus-within:border-line-strong">
      <textarea
        rows={1}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            send();
          }
        }}
        placeholder="Đặt câu hỏi về tài liệu…"
        className="field-sizing-content max-h-48 min-h-8 flex-1 resize-none bg-transparent py-1.5 outline-none placeholder:text-fg-subtle"
      />
      <Button
        variant="primary"
        size="icon"
        className="rounded-full"
        onClick={send}
        disabled={!value.trim() || disabled}
        aria-label="Gửi"
      >
        <ArrowUp className="size-4" />
      </Button>
    </div>
  );
}

function ChatWorkspace({ kbId }: { kbId: string }) {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const { data: kbs } = useKnowledgeBases();
  const conversations = useConversations(kbId);
  const chat = useChat(kbId);
  const bottom = useRef<HTMLDivElement>(null);

  const activeId = params.get("c");
  const active = conversations.items.find((c) => c.id === activeId);
  const pending = active?.turns.some((t) => !t.response && !t.error) ?? false;

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [active?.turns]);

  const ask = (question: string) => {
    const conv = active ?? conversations.create(question);
    if (!active) setParams({ c: conv.id });
    const turnId = crypto.randomUUID();
    const patch = (fields: Partial<Turn>) =>
      conversations.updateTurns(conv.id, (turns) => turns.map((t) => (t.id === turnId ? { ...t, ...fields } : t)));

    conversations.updateTurns(conv.id, (turns) => [...turns, { id: turnId, question }]);
    chat.mutate(
      { query: question, topK: TOP_K },
      {
        onSuccess: (response) => patch({ response }),
        onError: (err) => patch({ error: errorMessage(err) }),
      },
    );
  };

  return (
    <div className="flex h-full">
      <aside className="flex w-64 shrink-0 flex-col gap-3 px-5 pt-5 pb-4">
        <h1 className="text-2xl font-semibold">Hỏi đáp</h1>
        <label className="block space-y-1.5">
          <span className="text-xs text-fg-subtle">Bộ tài liệu</span>
          <select
            value={kbId}
            onChange={(e) => navigate(`/chat/${e.target.value}`)}
            className="h-8 w-full rounded-xl border border-line bg-input px-2 text-fg outline-none focus:border-accent"
          >
            {kbs?.map((kb) => (
              <option key={kb.id} value={kb.id} className="bg-component">
                {kb.name}
              </option>
            ))}
          </select>
        </label>
        <Button variant="outline" className="w-full" onClick={() => setParams({})}>
          <Plus className="size-4" />
          Cuộc hội thoại mới
        </Button>

        <p className="mt-2 text-xs text-fg-subtle">Cuộc hội thoại ({conversations.items.length})</p>
        <div className="-mx-1 min-h-0 flex-1 space-y-0.5 overflow-auto px-1">
          {conversations.items.map((c) => (
            <div
              key={c.id}
              role="button"
              tabIndex={0}
              onClick={() => setParams({ c: c.id })}
              onKeyDown={(e) => e.key === "Enter" && setParams({ c: c.id })}
              className={cn(
                "group flex h-9 cursor-pointer items-center gap-2 rounded-lg px-2.5",
                c.id === activeId ? "bg-card-hover text-fg" : "text-fg-muted hover:bg-card hover:text-fg",
              )}
            >
              <MessageSquare className="size-4 shrink-0" strokeWidth={1.5} />
              <span className="flex-1 truncate">{c.title}</span>
              <button
                type="button"
                aria-label="Xoá hội thoại"
                onClick={(e) => {
                  e.stopPropagation();
                  conversations.remove(c.id);
                  if (c.id === activeId) setParams({});
                }}
                className="invisible text-fg-subtle group-hover:visible hover:text-danger"
              >
                <Trash2 className="size-3.5" />
              </button>
            </div>
          ))}
        </div>
      </aside>

      <section className="mt-2.5 flex min-w-0 flex-1 flex-col rounded-tl-xl border-t border-l border-line">
        <div className="min-h-0 flex-1 overflow-auto">
          <div className="mx-auto max-w-3xl space-y-8 px-6 py-8">
            {active ? (
              active.turns.map((t) => <TurnView key={t.id} turn={t} />)
            ) : (
              <EmptyState
                icon={MessagesSquare}
                title="Bắt đầu cuộc hội thoại"
                description="Câu trả lời được tổng hợp từ tài liệu trong bộ đã chọn, kèm trích dẫn nguồn [n]."
              />
            )}
            <div ref={bottom} />
          </div>
        </div>
        <div className="mx-auto w-full max-w-3xl px-6 pb-6">
          <ChatInput onSend={ask} disabled={pending} />
          <p className="mt-2 text-center text-xs text-fg-subtle">
            Câu trả lời do mô hình cục bộ sinh ra, hãy kiểm tra lại với nguồn trích dẫn.
          </p>
        </div>
      </section>
    </div>
  );
}

export function ChatPage() {
  const { kbId } = useParams();
  const { data: kbs, isLoading } = useKnowledgeBases();

  if (isLoading) return <Spinner className="m-auto mt-20 size-6" />;
  if (!kbs?.length) {
    return (
      <EmptyState
        icon={Database}
        title="Chưa có bộ tài liệu"
        description="Hãy tạo bộ tài liệu và tải tệp lên trước khi hỏi đáp."
      />
    );
  }
  if (!kbId || !kbs.some((kb) => kb.id === kbId)) return <Navigate to={`/chat/${kbs[0].id}`} replace />;
  // key: đổi bộ tài liệu thì nạp lại lịch sử hội thoại tương ứng.
  return <ChatWorkspace key={kbId} kbId={kbId} />;
}
