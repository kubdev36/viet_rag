import { Database, type LucideIcon, MessageSquare, MessagesSquare, Plus, TextSearch } from "lucide-react";
import { type ReactNode, useState } from "react";
import { Link, useNavigate } from "react-router";

import { useKnowledgeBases } from "../api/queries";
import { Spinner } from "../components/ui/misc";
import { ALL_DATASETS, recentConversations } from "../lib/conversations";
import { cn, colorFor, formatDate } from "../lib/utils";
import { DatasetCard } from "./DatasetsPage";

const MAX_ITEMS = 5;

function Section({
  icon: Icon,
  title,
  moreTo,
  actions,
  children,
}: {
  icon: LucideIcon;
  title: string;
  moreTo?: string;
  actions?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="flex items-center gap-2.5 text-2xl font-semibold">
          <Icon className="size-6" strokeWidth={1.5} />
          {title}
        </h2>
        <div className="flex items-center gap-4">
          {moreTo && (
            <Link to={moreTo} className="text-fg-muted hover:text-fg">
              Xem tất cả
            </Link>
          )}
          {actions}
        </div>
      </div>
      {children}
    </section>
  );
}

/** Thẻ trống có dấu "+", bấm để tạo mới. */
function EmptyCard({ text, onClick }: { text: string; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex h-[118px] w-40 flex-col justify-between rounded-lg border border-dashed border-line-strong p-5 text-left text-sm transition-colors hover:bg-card"
    >
      <span>{text}</span>
      <Plus className="size-5" />
    </button>
  );
}

type AppTab = "chat" | "testing";

const APP_TABS: { value: AppTab; label: string; icon: LucideIcon }[] = [
  { value: "chat", label: "Hỏi đáp", icon: MessagesSquare },
  { value: "testing", label: "Kiểm thử truy xuất", icon: TextSearch },
];

/** Nhóm nút chuyển kiểu "segmented control". */
function Segmented({ value, onChange }: { value: AppTab; onChange: (v: AppTab) => void }) {
  return (
    <div role="tablist" className="flex rounded-lg bg-card p-1">
      {APP_TABS.map((t) => (
        <button
          key={t.value}
          type="button"
          role="tab"
          aria-selected={value === t.value}
          onClick={() => onChange(t.value)}
          className={cn(
            "h-7 rounded-md px-3 text-sm transition-colors",
            value === t.value ? "bg-canvas text-fg shadow-sm" : "text-fg-muted hover:text-fg",
          )}
        >
          {t.label}
        </button>
      ))}
    </div>
  );
}

const GRID = "grid gap-6 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 2xl:grid-cols-5";

export function HomePage() {
  const navigate = useNavigate();
  const [tab, setTab] = useState<AppTab>("chat");
  const { data: kbs, isLoading } = useKnowledgeBases();
  const activeTab = APP_TABS.find((t) => t.value === tab)!;
  const conversations = recentConversations(MAX_ITEMS);
  const kbName = new Map(kbs?.map((kb) => [kb.id, kb.name]));
  kbName.set(ALL_DATASETS, "Tất cả bộ tài liệu");
  // Hội thoại của bộ tài liệu đã xoá thì bỏ qua.
  const visibleConversations = conversations.filter((c) => !kbs || kbName.has(c.kbId));

  return (
    <div className="h-full overflow-auto">
      <div className="space-y-10 px-5 pt-6 pb-10">
        <h1 className="text-5xl font-bold tracking-tight">
          Chào mừng đến với{" "}
          <span className="bg-gradient-to-r from-[#7c3aed] via-[#6366f1] to-[#3b82f6] bg-clip-text text-transparent">
            RAG Studio
          </span>
        </h1>

        <Section icon={Database} title="Bộ tài liệu" moreTo={kbs?.length ? "/datasets" : undefined}>
          {isLoading ? (
            <Spinner className="size-6" />
          ) : kbs?.length ? (
            <div className={GRID}>
              {kbs.slice(0, MAX_ITEMS).map((kb) => (
                <DatasetCard key={kb.id} kb={kb} />
              ))}
            </div>
          ) : (
            <EmptyCard text="Chưa có bộ tài liệu nào" onClick={() => navigate("/datasets?create=1")} />
          )}
        </Section>

        <Section
          icon={activeTab.icon}
          title={activeTab.label}
          moreTo={tab === "chat" && visibleConversations.length ? "/chat" : undefined}
          actions={<Segmented value={tab} onChange={setTab} />}
        >
          {tab === "testing" ? (
            kbs?.length ? (
              <div className={GRID}>
                {kbs.slice(0, MAX_ITEMS).map((kb) => (
                  <Link
                    key={kb.id}
                    to={`/datasets/${kb.id}/testing`}
                    className="flex items-start gap-2 rounded-xl border border-line bg-input px-2.5 py-4 shadow-sm transition-shadow hover:shadow-md"
                  >
                    <div
                      className="flex size-8 shrink-0 items-center justify-center rounded-full text-sm font-semibold text-white"
                      style={{ background: colorFor(kb.name) }}
                    >
                      {kb.name.charAt(0).toUpperCase()}
                    </div>
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-base font-bold" title={kb.name}>
                        {kb.name}
                      </p>
                      <p className="mt-1 flex items-center gap-1 text-fg-muted">
                        <TextSearch className="size-3.5" />
                        Thử câu hỏi, xem chunk nào được lấy ra
                      </p>
                    </div>
                  </Link>
                ))}
              </div>
            ) : (
              <EmptyCard text="Chưa có bộ tài liệu để kiểm thử" onClick={() => navigate("/datasets?create=1")} />
            )
          ) : visibleConversations.length ? (
            <div className={GRID}>
              {visibleConversations.map((c) => (
                <Link
                  key={c.id}
                  to={c.kbId === ALL_DATASETS ? `/chat?c=${c.id}` : `/chat/${c.kbId}?c=${c.id}`}
                  className="flex items-start gap-2 rounded-xl border border-line bg-input px-2.5 py-4 shadow-sm transition-shadow hover:shadow-md"
                >
                  <div className="flex size-8 shrink-0 items-center justify-center rounded-full bg-accent-soft">
                    <MessageSquare className="size-4 text-accent" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-base font-bold" title={c.title}>
                      {c.title}
                    </p>
                    <p className="mt-1 truncate">{kbName.get(c.kbId) ?? "…"}</p>
                    <p className="truncate text-fg-muted">{formatDate(c.createdAt)}</p>
                  </div>
                </Link>
              ))}
            </div>
          ) : (
            <EmptyCard text="Chưa có cuộc hội thoại nào" onClick={() => navigate("/chat")} />
          )}
        </Section>
      </div>
    </div>
  );
}
