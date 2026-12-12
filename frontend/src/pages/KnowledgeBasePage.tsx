import { NavLink, Outlet, useNavigate } from "react-router";

import { useDeleteKnowledgeBase, useKnowledgeBase } from "../api/queries";
import { Button, ErrorText } from "../components/ui";
import { useKbId } from "../hooks/useKbId";

const TABS = [
  { to: "documents", label: "Tài liệu" },
  { to: "chat", label: "Hỏi đáp" },
  { to: "search", label: "Kiểm thử tìm kiếm" },
];

export function KnowledgeBasePage() {
  const kbId = useKbId();
  const { data: kb, error } = useKnowledgeBase(kbId);
  const remove = useDeleteKnowledgeBase();
  const navigate = useNavigate();

  const onDelete = () => {
    if (!kb || !confirm(`Xoá bộ tài liệu "${kb.name}" cùng toàn bộ tài liệu bên trong?`)) return;
    remove.mutate(kb.id, { onSuccess: () => navigate("/") });
  };

  if (error) return <ErrorText error={error} />;

  return (
    <div className="mx-auto max-w-5xl">
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-semibold">{kb?.name ?? "…"}</h1>
          {kb && <p className="mt-1 text-sm text-slate-500">{kb.n_documents} tài liệu</p>}
        </div>
        <Button variant="danger" onClick={onDelete} disabled={!kb || remove.isPending}>
          Xoá bộ tài liệu
        </Button>
      </div>

      <div className="mt-6 flex gap-1 border-b border-slate-200">
        {TABS.map((tab) => (
          <NavLink
            key={tab.to}
            to={tab.to}
            className={({ isActive }) =>
              `-mb-px border-b-2 px-4 py-2 text-sm font-medium ${
                isActive ? "border-blue-600 text-blue-700" : "border-transparent text-slate-600 hover:text-slate-900"
              }`
            }
          >
            {tab.label}
          </NavLink>
        ))}
      </div>

      <div className="mt-6">
        <Outlet />
      </div>
    </div>
  );
}
