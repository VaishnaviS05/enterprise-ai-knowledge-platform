import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";

import { api } from "./api";
import type {
  AnalyticsOverview,
  ChatConversation,
  ChatMessage,
  ChatSource,
  DocumentRecord,
} from "./api";

function messageFromError(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong. Please try again.";
}

export function ChatWorkspace({
  token,
  documents,
  enabled,
  onOpenSource,
}: {
  token: string;
  documents: DocumentRecord[];
  enabled: boolean;
  onOpenSource: (source: ChatSource) => void;
}) {
  const [conversations, setConversations] = useState<ChatConversation[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [selectedDocumentIds, setSelectedDocumentIds] = useState<string[]>([]);
  const [question, setQuestion] = useState("");
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isSending, setIsSending] = useState(false);
  const controller = useRef<AbortController | null>(null);

  async function refreshConversations() {
    const items = await api.chatConversations(token);
    setConversations(items);
  }

  useEffect(() => {
    let active = true;
    api.chatConversations(token)
      .then((items) => {
        if (active) setConversations(items);
      })
      .catch((caught: unknown) => {
        if (active) setError(messageFromError(caught));
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => {
      active = false;
      controller.current?.abort();
    };
  }, [token]);

  async function openConversation(id: string) {
    setError("");
    setIsLoading(true);
    try {
      const conversation = await api.chatConversation(token, id);
      setConversationId(conversation.id);
      setSelectedDocumentIds(conversation.document_ids);
      setMessages(conversation.messages);
    } catch (caught) {
      setError(messageFromError(caught));
    } finally {
      setIsLoading(false);
    }
  }

  function startNewConversation() {
    controller.current?.abort();
    setConversationId(null);
    setMessages([]);
    setQuestion("");
    setSelectedDocumentIds([]);
    setError("");
  }

  async function sendQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const submittedQuestion = question.trim();
    if (!submittedQuestion || isSending) return;
    setQuestion("");
    setError("");
    const pendingId = `pending-${Date.now()}`;
    const userMessage: ChatMessage = {
      id: pendingId,
      role: "user",
      content: submittedQuestion,
      sources: [],
      created_at: new Date().toISOString(),
    };
    setMessages((current) => [...current, userMessage]);
    const activeController = new AbortController();
    controller.current = activeController;
    setIsSending(true);

    try {
      const result = await api.sendChatMessage(
        token,
        submittedQuestion,
        conversationId,
        selectedDocumentIds,
        activeController.signal,
      );
      setConversationId(result.conversation_id);
      setMessages((current) => [
        ...current.filter((item) => item.id !== pendingId),
        userMessage,
        result.message,
      ]);
      await refreshConversations();
    } catch (caught) {
      if (caught instanceof DOMException && caught.name === "AbortError") {
        setError("Request canceled. The server may finish processing this message.");
      } else {
        setError(messageFromError(caught));
        setMessages((current) => current.filter((item) => item.id !== pendingId));
      }
    } finally {
      if (controller.current === activeController) controller.current = null;
      setIsSending(false);
    }
  }

  async function removeConversation(id: string) {
    setError("");
    try {
      await api.deleteConversation(token, id);
      setConversations((items) => items.filter((item) => item.id !== id));
      if (conversationId === id) startNewConversation();
    } catch (caught) {
      setError(messageFromError(caught));
    }
  }

  return (
    <section className="chat-workspace" aria-label="Document assistant">
      <aside className="chat-sidebar">
        <button className="button button-primary button-wide" onClick={startNewConversation}>
          + New conversation
        </button>
        <h2>Recent conversations</h2>
        {isLoading && <p className="feature-muted">Loading conversations…</p>}
        {!isLoading && conversations.length === 0 && (
          <p className="feature-muted">Your questions will be saved here.</p>
        )}
        <ul className="conversation-list">
          {conversations.map((conversation) => (
            <li key={conversation.id}>
              <button
                className={conversationId === conversation.id ? "conversation-link active" : "conversation-link"}
                onClick={() => void openConversation(conversation.id)}
              >
                {conversation.title}
              </button>
              <button
                className="conversation-delete"
                aria-label={`Delete ${conversation.title}`}
                title="Delete conversation"
                onClick={() => void removeConversation(conversation.id)}
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      </aside>

      <div className="chat-main">
        <header className="feature-heading">
          <span className="eyebrow">GROUNDED IN YOUR DOCUMENTS</span>
          <h1>Ask your knowledge base</h1>
          <p>Answers use only documents you are allowed to access and include source excerpts.</p>
        </header>
        {!enabled && (
          <div className="alert alert-error" role="status">
            AI chat is unavailable. Set AI_ENABLED=true and configure OPENAI_API_KEY on the backend.
          </div>
        )}

        <fieldset className="document-scope">
          <legend>Search scope</legend>
          <label>
            <input
              type="checkbox"
              checked={selectedDocumentIds.length === 0}
              onChange={() => setSelectedDocumentIds([])}
            />
            All accessible documents
          </label>
          <details>
            <summary>Select specific documents</summary>
            <div className="scope-options">
              {documents
                .filter((document) =>
                  document.processing_status === "completed" &&
                  document.embedding_status === "completed",
                )
                .map((document) => (
                  <label key={document.id}>
                    <input
                      type="checkbox"
                      checked={selectedDocumentIds.includes(document.id)}
                      onChange={(event) => {
                        setSelectedDocumentIds((current) =>
                          event.target.checked
                            ? [...current, document.id]
                            : current.filter((id) => id !== document.id),
                        );
                      }}
                    />
                    {document.original_filename}
                  </label>
                ))}
            </div>
          </details>
        </fieldset>

        {error && <div className="alert alert-error" role="alert">{error}</div>}
        <div className="chat-messages" aria-live="polite">
          {messages.length === 0 && !isSending && (
            <div className="chat-empty">
              <span className="empty-icon">✦</span>
              <h2>Ask a question about your documents</h2>
              <p>For example: “What is our process for requesting leave?”</p>
            </div>
          )}
          {messages.map((message) => (
            <article className={`chat-message chat-message-${message.role}`} key={message.id}>
              <span className="chat-role">{message.role === "user" ? "You" : "Knowledge assistant"}</span>
              <p>{message.content}</p>
              {message.sources.length > 0 && (
                <div className="chat-sources">
                  <b>Sources</b>
                  {message.sources.map((source, index) => (
                    <details key={`${source.document_id}-${source.chunk_index}`}>
                      <summary>
                        [{index + 1}] {source.filename}
                        {source.page_number ? ` · page ${source.page_number}` : ""}
                      </summary>
                      <blockquote>{source.excerpt}</blockquote>
                      <button
                        type="button"
                        className="text-button"
                        onClick={() => onOpenSource(source)}
                      >
                        Open document
                      </button>
                    </details>
                  ))}
                </div>
              )}
            </article>
          ))}
          {isSending && (
            <div className="chat-progress" role="status">
              <span className="loading-dot" /> Searching sources and preparing an answer…
            </div>
          )}
        </div>

        <form className="chat-composer" onSubmit={(event) => void sendQuestion(event)}>
          <label className="visually-hidden" htmlFor="chat-question">Ask a question</label>
          <textarea
            id="chat-question"
            maxLength={4000}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Ask a question about the documents you can access…"
            rows={2}
            value={question}
            disabled={!enabled || isSending}
          />
          {isSending ? (
            <button
              className="button button-secondary"
              type="button"
              onClick={() => controller.current?.abort()}
            >
              Cancel
            </button>
          ) : (
            <button className="button button-primary" disabled={!enabled || !question.trim()}>
              Send
            </button>
          )}
        </form>
        <p className="chat-disclaimer">AI responses can be inaccurate. Verify important details against the cited source documents.</p>
      </div>
    </section>
  );
}

export function AnalyticsWorkspace({ token }: { token: string }) {
  const [days, setDays] = useState(30);
  const [data, setData] = useState<AnalyticsOverview | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api.analytics(token, days)
      .then((result) => {
        if (active) {
          setData(result);
          setError("");
        }
      })
      .catch((caught: unknown) => {
        if (active) setError(messageFromError(caught));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [token, days]);

  const maximum = Math.max(1, ...(data?.upload_trend.map((item) => item.count) ?? []));
  return (
    <section className="analytics-workspace">
      <div className="feature-heading analytics-title">
        <div>
          <span className="eyebrow">WORKSPACE INSIGHTS</span>
          <h1>Analytics</h1>
          <p>Usage and processing metrics for documents you can access.</p>
        </div>
        <label className="period-select">
          Time range
          <select value={days} onChange={(event) => setDays(Number(event.target.value))}>
            <option value={7}>7 days</option>
            <option value={30}>30 days</option>
            <option value={90}>90 days</option>
            <option value={365}>12 months</option>
          </select>
        </label>
      </div>
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      {loading && <p className="feature-muted">Loading analytics…</p>}
      {data && (
        <>
          <div className="metrics-grid analytics-metrics">
            <MetricCard label="Documents" value={data.total_documents} />
            <MetricCard label="Users" value={data.total_users ?? "—"} />
            <MetricCard label="Processed successfully" value={data.processing.success_count} />
            <MetricCard label="Processing failures" value={data.processing.failure_count} />
            <MetricCard label="OCR documents" value={data.ocr_documents} />
            <MetricCard label="Indexed chunks" value={data.embedding.indexed_count} />
            <MetricCard label="AI chat messages" value={data.chat_messages} />
            <MetricCard label="Retrieved sources" value={data.retrieval_source_count} />
            <MetricCard label="Storage" value={`${(data.storage_bytes / (1024 * 1024)).toFixed(1)} MB`} />
          </div>
          <article className="content-card upload-chart">
            <div className="section-heading">
              <div><span className="eyebrow">DOCUMENT ACTIVITY</span><h2>Uploads over time</h2></div>
            </div>
            {data.upload_trend.length === 0 ? (
              <p className="chart-empty">No uploads in this date range.</p>
            ) : (
              <div className="chart-bars" role="img" aria-label={`Document uploads over the last ${days} days`}>
                {data.upload_trend.map((item) => (
                  <div className="chart-bar-column" key={item.date} title={`${item.date}: ${item.count} uploads`}>
                    <span>{item.count}</span>
                    <div className="chart-bar-track">
                      <i style={{ height: `${Math.max(4, item.count / maximum * 100)}%` }} />
                    </div>
                    <small>{new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" }).format(new Date(item.date))}</small>
                  </div>
                ))}
              </div>
            )}
          </article>
        </>
      )}
    </section>
  );
}

function MetricCard({ label, value }: { label: string; value: string | number }) {
  return (
    <article className="metric-card">
      <div className="metric-top"><span className="metric-trend">WORKSPACE</span></div>
      <strong>{value}</strong>
      <span className="metric-label">{label}</span>
    </article>
  );
}
