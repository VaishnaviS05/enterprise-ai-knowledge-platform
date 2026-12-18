export interface User {
  id: string;
  full_name: string;
  email: string;
  role: "admin" | "employee" | string;
  is_active: boolean;
  created_at: string;
}

export interface DocumentRecord {
  id: string;
  filename: string;
  original_filename: string;
  file_type: string;
  file_size: number;
  uploaded_by: string;
  created_at: string;
  processing_status: "pending" | "processing" | "completed" | "failed" | string;
  processing_error: string | null;
  embedding_status?: "pending" | "completed" | "failed" | string;
  embedding_model?: string | null;
  embedding_error?: string | null;
  ocr_used?: boolean;
  category?: string | null;
  department?: string | null;
  processed_at: string | null;
}

export interface SearchFilters {
  q?: string;
  file_type?: string;
  date_from?: string;
  date_to?: string;
  user_id?: string;
  category?: string;
  department?: string;
  sort_by?: "name" | "type" | "size" | "created_at";
  order?: "asc" | "desc";
  page?: number;
  page_size?: number;
}

export interface SearchResult {
  items: DocumentRecord[];
  total: number;
  page: number;
  page_size: number;
}

export interface ServerNotification {
  id: string;
  document_id: string | null;
  kind: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

export interface ChatSource {
  document_id: string;
  filename: string;
  page_number: number | null;
  chunk_index: number;
  excerpt: string;
  relevance: number;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources: ChatSource[];
  created_at: string;
}

export interface ChatConversation {
  id: string;
  title: string;
  document_ids: string[];
  created_at: string;
  updated_at: string;
}

export interface AnalyticsOverview {
  period_days: number;
  total_documents: number;
  total_users: number | null;
  upload_trend: Array<{ date: string; count: number }>;
  processing: {
    by_status: Record<string, number>;
    success_count: number;
    failure_count: number;
  };
  ocr_documents: number;
  embedding: {
    indexed_count: number;
    failed_count: number;
    pending_count: number;
  };
  chat_messages: number;
  storage_bytes: number;
  retrieval_source_count: number;
}

interface ApiErrorBody {
  detail?: string | Array<{ msg?: string }>;
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "/api").replace(/\/$/, "");

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string,
): Promise<T> {
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    const body = (await response.json().catch(() => ({}))) as ApiErrorBody;
    const detail = body.detail;
    const message = Array.isArray(detail)
      ? detail.map((item) => item.msg).filter(Boolean).join(", ")
      : detail || `Request failed (${response.status})`;
    throw new ApiError(message, response.status);
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const api = {
  register: (fullName: string, email: string, password: string) =>
    request<User>("/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        full_name: fullName,
        email,
        password,
      }),
    }),

  login: (email: string, password: string) => {
    const body = new URLSearchParams({ username: email, password });
    return request<{ access_token: string; token_type: string }>("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body,
    });
  },

  currentUser: (token: string) => request<User>("/users/me", {}, token),
  documents: (token: string) => request<DocumentRecord[]>("/documents/", {}, token),
  document: (token: string, documentId: string) =>
    request<DocumentRecord>(`/documents/${documentId}`, {}, token),

  searchDocuments: (
    token: string,
    filters: SearchFilters,
    signal?: AbortSignal,
  ) => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
      if (value !== undefined && value !== "") params.set(key, String(value));
    });
    return request<SearchResult>(
      `/documents/search?${params.toString()}`,
      { signal },
      token,
    );
  },

  upload: (token: string, file: File, category?: string, department?: string) => {
    const body = new FormData();
    body.append("file", file);
    if (category) body.append("category", category);
    if (department) body.append("department", department);
    return request<DocumentRecord & { message: string }>(
      "/documents/upload",
      { method: "POST", body },
      token,
    );
  },

  documentText: (token: string, documentId: string) =>
    request<{ document_id: string; processing_status: string; extracted_text: string }>(
      `/documents/${documentId}/text`,
      {},
      token,
    ),

  download: (token: string, documentId: string) =>
    fetch(`${API_BASE}/documents/${documentId}/download`, {
      headers: { Authorization: `Bearer ${token}` },
    }).then(async (response) => {
      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as ApiErrorBody;
        throw new ApiError(
          typeof body.detail === "string"
            ? body.detail
            : `Download failed (${response.status})`,
          response.status,
        );
      }
      return response.blob();
    }),

  deleteDocument: (token: string, documentId: string) =>
    request<{ message: string }>(
      `/documents/${documentId}`,
      { method: "DELETE" },
      token,
    ),

  reindexDocument: (token: string, documentId: string) =>
    request<{
      document_id: string;
      embedding_status: string;
      embedding_model: string;
      indexed_chunks: number;
    }>(`/documents/${documentId}/index`, { method: "POST" }, token),

  documentSummary: (
    token: string,
    documentId: string,
    summaryType: "short" | "detailed",
  ) =>
    request<{
      summary: string;
      summary_type: string;
      key_points: string[];
      sources: Array<{ chunk_index: number; page_number: number | null }>;
      cached: boolean;
      created_at: string;
    }>(`/documents/${documentId}/summary`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ summary_type: summaryType }),
    }, token),

  analytics: (token: string, days = 30) =>
    request<AnalyticsOverview>(`/analytics/overview?days=${days}`, {}, token),

  notifications: (token: string) =>
    request<{ items: ServerNotification[]; unread_count: number }>(
      "/notifications/",
      {},
      token,
    ),

  markNotificationRead: (token: string, notificationId: string) =>
    request<void>(
      `/notifications/${notificationId}/read`,
      { method: "PATCH" },
      token,
    ),

  markAllNotificationsRead: (token: string) =>
    request<{ updated_count: number }>(
      "/notifications/read-all",
      { method: "POST" },
      token,
    ),

  users: (token: string) => request<User[]>("/users/", {}, token),

  chatConversations: (token: string) =>
    request<ChatConversation[]>("/chat/conversations", {}, token),

  chatConversation: (token: string, conversationId: string) =>
    request<ChatConversation & { messages: ChatMessage[] }>(
      `/chat/conversations/${conversationId}`,
      {},
      token,
    ),

  sendChatMessage: (
    token: string,
    question: string,
    conversationId: string | null,
    documentIds: string[],
    signal?: AbortSignal,
  ) =>
    request<{
      conversation_id: string;
      message: ChatMessage;
    }>("/chat/message", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        conversation_id: conversationId,
        document_ids: documentIds,
      }),
      signal,
    }, token),

  deleteConversation: (token: string, conversationId: string) =>
    request<void>(`/chat/conversations/${conversationId}`, {
      method: "DELETE",
    }, token),

  logout: (token: string) =>
    request<void>("/auth/logout", { method: "POST" }, token),

  healthFeatures: () =>
    request<{ chat_enabled: boolean; embedding_model: string; llm_model: string }>(
      "/health/features",
    ),
};
