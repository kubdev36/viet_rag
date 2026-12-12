import { createBrowserRouter, Navigate } from "react-router";

import { AppLayout } from "./components/layout/AppLayout";
import { DatasetLayout } from "./components/layout/DatasetLayout";
import { ChatPage } from "./pages/ChatPage";
import { ChunkPage } from "./pages/ChunkPage";
import { DatasetsPage } from "./pages/DatasetsPage";
import { FilesPage } from "./pages/FilesPage";
import { HomePage } from "./pages/HomePage";
import { TestingPage } from "./pages/TestingPage";

export const router = createBrowserRouter([
  {
    element: <AppLayout />,
    children: [
      { index: true, element: <HomePage /> },
      { path: "datasets", element: <DatasetsPage /> },
      {
        path: "datasets/:kbId",
        element: <DatasetLayout />,
        children: [
          { index: true, element: <FilesPage /> },
          { path: "testing", element: <TestingPage /> },
        ],
      },
      { path: "datasets/:kbId/documents/:docId", element: <ChunkPage /> },
      { path: "chat", element: <ChatPage /> },
      { path: "chat/:kbId", element: <ChatPage /> },
      { path: "*", element: <Navigate to="/" replace /> },
    ],
  },
]);
