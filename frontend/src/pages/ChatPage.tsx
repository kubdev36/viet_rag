import {
  ArrowUp,
  Bot,
  Check,
  ChevronDown,
  Copy,
  Database,
  FolderOpen,
  Library,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  SquarePen,
  TextSearch,
  Trash2,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Navigate, useNavigate, useParams, useSearchParams } from "react-router";

import { useChat, useKnowledgeBases } from "../api/queries";
import type { ChatResponse, ChatSource } from "../api/types";
import { Button } from "../components/ui/Button";
import { Menu } from "../components/ui/Menu";
import { EmptyState, FileIcon, Spinner } from "../components/ui/misc";
import { ALL_DATASETS, type Turn, useConversations } from "../lib/conversations";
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
            {source.location ? (
              <span className="shrink-0 text-fg-subtle">· {source.location}</span>
            ) : (
              source.page != null && <span className="shrink-0 text-fg-subtle">· trang {source.page}</span>
            )}
          </span>
          {/* Lịch sử cũ (trước khi hỏi được nhiều bộ tài liệu) không có kb_name. */}
          {source.kb_name && (
            <span className="mb-1.5 flex items-center gap-1 text-fg-subtle">
              <Database className="size-3" />
              {source.kb_name}
            </span>
          )}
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
                      title={
                        [s.heading, s.kb_name && `Bộ tài liệu: ${s.kb_name}`].filter(Boolean).join(" — ") ||
                        undefined
                      }
                      className="flex max-w-64 items-center gap-1.5 rounded-md border border-line px-2 py-1 text-xs text-fg-muted"
                    >
                      <span className="font-semibold text-accent">{s.n}</span>
                      <FileIcon filename={s.filename} className="size-3.5" />
                      <span className="truncate">{s.filename}</span>
                      {s.location ? (
                        <span className="shrink-0 text-fg-subtle">{s.location}</span>
                      ) : (
                        s.page != null && <span className="shrink-0 text-fg-subtle">tr. {s.page}</span>
                      )}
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

function ChatInput({
  onSend,
  disabled,
  hero = false,
  placeholder,
}: {
  onSend: (q: string) => void;
  disabled: boolean;
  hero?: boolean;
  placeholder: string;
}) {
  const [value, setValue] = useState("");
  const send = () => {
    const q = value.trim();
    if (!q || disabled) return;
    onSend(q);
    setValue("");
  };
  return (
    <div
      className={cn(
        "flex items-end gap-2 rounded-[28px] border border-line bg-canvas py-2 pr-2 pl-5 transition-shadow",
        "focus-within:border-line-strong",
        hero ? "shadow-[0_4px_24px_rgba(0,0,0,0.06)]" : "shadow-sm",
      )}
    >
      <textarea
        rows={1}
        autoFocus={hero}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            send();
          }
        }}
        placeholder={placeholder}
        className="field-sizing-content max-h-48 min-h-9 flex-1 resize-none bg-transparent py-2 text-base outline-none placeholder:text-fg-subtle"
      />
      <button
        type="button"
        onClick={send}
        disabled={!value.trim() || disabled}
        aria-label="Gửi"
        className="flex size-9 shrink-0 items-center justify-center rounded-full bg-accent text-white transition-opacity hover:opacity-90 disabled:opacity-30"
      >
        <ArrowUp className="size-4" strokeWidth={2.25} />
      </button>
    </div>
  );
}

const SIDEBAR_KEY = "rag-studio-chat-sidebar-collapsed";
const RECENT_LIMIT = 12;

const SIDE_ITEM =
  "flex h-9 w-full items-center gap-2.5 rounded-lg px-2.5 text-left text-fg transition-colors hover:bg-card-hover";

/** kbId = null: hỏi trên mọi bộ tài liệu. */
function ChatWorkspace({ kbId }: { kbId: string | null }) {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const { data: kbs } = useKnowledgeBases();
  const conversations = useConversations(kbId ?? ALL_DATASETS);
  const chat = useChat(kbId);
  const bottom = useRef<HTMLDivElement>(null);
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem(SIDEBAR_KEY) === "1");
  const [searching, setSearching] = useState(false);
  const [filter, setFilter] = useState("");
  const [showAll, setShowAll] = useState(false);

  const kbName = kbId ? (kbs?.find((kb) => kb.id === kbId)?.name ?? "") : "Tất cả bộ tài liệu";
  const activeId = params.get("c");
  const active = conversations.items.find((c) => c.id === activeId);
  const pending = active?.turns.some((t) => !t.response && !t.error) ?? false;

  const q = filter.trim().toLowerCase();
  const matching = conversations.items.filter((c) => !q || c.title.toLowerCase().includes(q));
  const recents = showAll || q ? matching : matching.slice(0, RECENT_LIMIT);

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [active?.turns]);

  const toggleCollapsed = () => {
    localStorage.setItem(SIDEBAR_KEY, collapsed ? "0" : "1");
    setCollapsed(!collapsed);
  };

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

  const placeholder = kbId ? `Hỏi về ${kbName || "bộ tài liệu"}…` : "Hỏi bất cứ điều gì trong tài liệu của bạn…";

  return (
    <div className="flex h-full border-t border-line">
      {/* Thanh bên: chọn bộ tài liệu, lối tắt, hội thoại gần đây. */}
      <aside
        className={cn(
          "flex shrink-0 flex-col border-r border-line bg-panel transition-[width] duration-200",
          collapsed ? "w-14 items-center" : "w-72",
        )}
      >
        <div className={cn("flex h-14 shrink-0 items-center gap-1 px-2", collapsed && "justify-center")}>
          {!collapsed && (
            <Menu
              align="left"
              trigger={(p) => (
                <button
                  type="button"
                  {...p}
                  className="flex min-w-0 items-center gap-1 rounded-lg px-2.5 py-1.5 text-lg font-semibold hover:bg-card-hover"
                >
                  <span className="truncate">{kbName || "Chọn bộ tài liệu"}</span>
                  <ChevronDown className="size-4 shrink-0 text-fg-muted" />
                </button>
              )}
              items={[
                { label: "Tất cả bộ tài liệu", icon: kbId === null ? Check : Library, onSelect: () => navigate("/chat") },
                ...(kbs ?? []).map((kb) => ({
                  label: kb.name,
                  icon: kb.id === kbId ? Check : Database,
                  onSelect: () => navigate(`/chat/${kb.id}`),
                })),
              ]}
            />
          )}
          {!collapsed && <div className="flex-1" />}
          {!collapsed && (
            <Button
              variant="ghost"
              size="icon"
              aria-label="Tìm hội thoại"
              title="Tìm hội thoại"
              onClick={() => {
                setSearching((s) => !s);
                setFilter("");
              }}
            >
              <Search className="size-[18px]" strokeWidth={1.75} />
            </Button>
          )}
          <Button
            variant="ghost"
            size="icon"
            aria-label={collapsed ? "Mở thanh bên" : "Thu gọn thanh bên"}
            title={collapsed ? "Mở thanh bên" : "Thu gọn thanh bên"}
            onClick={toggleCollapsed}
          >
            {collapsed ? (
              <PanelLeftOpen className="size-[18px]" strokeWidth={1.75} />
            ) : (
              <PanelLeftClose className="size-[18px]" strokeWidth={1.75} />
            )}
          </Button>
        </div>

        <nav className={cn("flex flex-col gap-0.5 px-2", collapsed && "items-center")}>
          {[
            {
              label: "Cuộc hội thoại mới",
              icon: SquarePen,
              onClick: () => setParams({}),
              active: !active,
            },
            // Lối tắt tới trang của bộ tài liệu chỉ có khi đang hỏi trên một bộ cụ thể.
            ...(kbId
              ? [
                  { label: "Tệp tài liệu", icon: FolderOpen, onClick: () => navigate(`/datasets/${kbId}`) },
                  {
                    label: "Kiểm thử truy xuất",
                    icon: TextSearch,
                    onClick: () => navigate(`/datasets/${kbId}/testing`),
                  },
                ]
              : [{ label: "Bộ tài liệu", icon: Database, onClick: () => navigate("/datasets") }]),
          ].map(({ label, icon: Icon, onClick, active: isActive }) => (
            <button
              key={label}
              type="button"
              onClick={onClick}
              title={collapsed ? label : undefined}
              className={cn(SIDE_ITEM, isActive && "bg-card-hover", collapsed && "w-9 justify-center px-0")}
            >
              <Icon className="size-[18px] shrink-0" strokeWidth={1.75} />
              {!collapsed && <span className="truncate">{label}</span>}
            </button>
          ))}
        </nav>

        {!collapsed && (
          <div className="mt-6 flex min-h-0 flex-1 flex-col">
            {searching && (
              <div className="px-2 pb-2">
                <input
                  autoFocus
                  value={filter}
                  onChange={(e) => setFilter(e.target.value)}
                  onKeyDown={(e) => e.key === "Escape" && (setSearching(false), setFilter(""))}
                  placeholder="Tìm hội thoại…"
                  className="h-8 w-full rounded-lg border border-line bg-canvas px-2.5 outline-none focus:border-accent"
                />
              </div>
            )}
            <p className="px-4 pb-2 text-fg-subtle">Gần đây</p>
            <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
              {recents.length === 0 && (
                <p className="px-2.5 py-1 text-fg-subtle">{q ? "Không tìm thấy" : "Chưa có hội thoại nào"}</p>
              )}
              {recents.map((c) => (
                <div
                  key={c.id}
                  role="button"
                  tabIndex={0}
                  onClick={() => setParams({ c: c.id })}
                  onKeyDown={(e) => e.key === "Enter" && setParams({ c: c.id })}
                  className={cn(
                    "group flex h-9 cursor-pointer items-center gap-2 rounded-lg px-2.5",
                    c.id === activeId ? "bg-card-hover" : "hover:bg-card-hover",
                  )}
                >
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
              {!q && !showAll && matching.length > RECENT_LIMIT && (
                <button
                  type="button"
                  onClick={() => setShowAll(true)}
                  className="px-2.5 py-2 text-fg-subtle hover:text-fg"
                >
                  Xem thêm
                </button>
              )}
            </div>
          </div>
        )}
      </aside>

      {/* Vùng trò chuyện */}
      <section className="flex min-w-0 flex-1 flex-col">
        {active ? (
          <>
            <div className="min-h-0 flex-1 overflow-auto">
              <div className="mx-auto max-w-3xl space-y-8 px-6 py-8">
                {active.turns.map((t) => (
                  <TurnView key={t.id} turn={t} />
                ))}
                <div ref={bottom} />
              </div>
            </div>
            <div className="mx-auto w-full max-w-3xl px-6 pb-5">
              <ChatInput onSend={ask} disabled={pending} placeholder={placeholder} />
              <p className="mt-2 text-center text-xs text-fg-subtle">
                Câu trả lời do mô hình cục bộ sinh ra, hãy kiểm tra lại với nguồn trích dẫn.
              </p>
            </div>
          </>
        ) : (
          // Chưa có tin nhắn: câu hỏi và ô nhập nằm giữa màn hình.
          <div className="flex flex-1 flex-col items-center justify-center px-6 pb-[12vh]">
            <h1 className="mb-7 text-center text-[28px] leading-tight">
              {kbId ? (
                <>
                  Bạn muốn biết gì trong <span className="font-semibold">{kbName || "bộ tài liệu"}</span>?
                </>
              ) : (
                "Bạn muốn tìm hiểu điều gì?"
              )}
            </h1>
            <div className="w-full max-w-3xl">
              <ChatInput hero onSend={ask} disabled={false} placeholder={placeholder} />
            </div>
            <p className="mt-3 text-sm text-fg-subtle">
              {kbId
                ? "Câu trả lời kèm trích dẫn [n] tới đúng đoạn nguồn."
                : `Tìm trong cả ${kbs?.length ?? 0} bộ tài liệu, kèm trích dẫn [n] tới đúng đoạn nguồn.`}
            </p>
          </div>
        )}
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
  if (kbId && !kbs.some((kb) => kb.id === kbId)) return <Navigate to="/chat" replace />;
  // key: đổi bộ tài liệu thì nạp lại lịch sử hội thoại tương ứng.
  return <ChatWorkspace key={kbId ?? ALL_DATASETS} kbId={kbId ?? null} />;
}
