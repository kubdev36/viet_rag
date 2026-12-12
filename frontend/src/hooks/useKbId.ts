import { useParams } from "react-router";

/** id bộ tài liệu từ URL /kb/:kbId. Chỉ dùng bên trong route đó. */
export function useKbId(): string {
  const { kbId } = useParams();
  if (!kbId) throw new Error("useKbId chỉ dùng được trong route /kb/:kbId");
  return kbId;
}
