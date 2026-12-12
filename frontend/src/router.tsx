import { createBrowserRouter, Navigate } from "react-router";

import { AppLayout } from "./components/layout/AppLayout";
import { ChatTab } from "./features/chat/ChatTab";
import { DocumentsTab } from "./features/documents/DocumentsTab";
import { SearchTab } from "./features/search/SearchTab";
import { HomePage } from "./pages/HomePage";
import { KnowledgeBasePage } from "./pages/KnowledgeBasePage";

export const router = createBrowserRouter([
  {
    path: "/",
    element: <AppLayout />,
    children: [
      { index: true, element: <HomePage /> },
      {
        path: "kb/:kbId",
        element: <KnowledgeBasePage />,
        children: [
          { index: true, element: <Navigate to="documents" replace /> },
          { path: "documents", element: <DocumentsTab /> },
          { path: "chat", element: <ChatTab /> },
          { path: "search", element: <SearchTab /> },
        ],
      },
    ],
  },
]);
