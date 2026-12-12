import { type FormEvent, useState } from "react";
import { Link, NavLink, useNavigate } from "react-router";

import { useCreateKnowledgeBase, useKnowledgeBases } from "../../api/queries";
import { Button, ErrorText, inputClass } from "../ui";

export function Sidebar() {
  const { data: kbs, isLoading, error } = useKnowledgeBases();
  const create = useCreateKnowledgeBase();
  const navigate = useNavigate();
  const [name, setName] = useState("");

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    create.mutate(name.trim(), {
      onSuccess: (kb) => {
        setName("");
        navigate(`/kb/${kb.id}`);
      },
    });
  };

  return (
    <aside className="flex w-72 shrink-0 flex-col border-r border-slate-200 bg-white">
      <Link to="/" className="border-b border-slate-200 px-5 py-4 text-lg font-semibold">
        VietRAG
      </Link>

      <nav className="flex-1 overflow-y-auto p-3">
        <p className="px-2 pb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Bộ tài liệu</p>
        {isLoading && <p className="px-2 text-sm text-slate-500">Đang tải…</p>}
        <ErrorText error={error} />
        {kbs?.length === 0 && <p className="px-2 text-sm text-slate-500">Chưa có bộ tài liệu nào.</p>}
        <ul className="space-y-0.5">
          {kbs?.map((kb) => (
            <li key={kb.id}>
              <NavLink
                to={`/kb/${kb.id}`}
                className={({ isActive }) =>
                  `flex items-center justify-between rounded-md px-2 py-1.5 text-sm ${
                    isActive ? "bg-blue-50 font-medium text-blue-700" : "text-slate-700 hover:bg-slate-100"
                  }`
                }
              >
                <span className="truncate">{kb.name}</span>
                <span className="ml-2 text-xs text-slate-400">{kb.n_documents}</span>
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      <form onSubmit={onSubmit} className="border-t border-slate-200 p-3">
        <input
          className={`${inputClass} w-full`}
          placeholder="Tên bộ tài liệu mới"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <Button type="submit" variant="primary" className="mt-2 w-full" disabled={create.isPending || !name.trim()}>
          Tạo bộ tài liệu
        </Button>
        <ErrorText error={create.error} />
      </form>
    </aside>
  );
}
