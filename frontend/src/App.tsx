import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";

import { api, ApiError } from "./api";
import type {
  AnalyticsOverview,
  ChatSource,
  DocumentRecord,
  ServerNotification,
  User,
} from "./api";
import { AnalyticsWorkspace, ChatWorkspace } from "./features";

type View = "overview" | "documents" | "chat" | "analytics" | "settings";
type Preview = {
  document: DocumentRecord;
  text: string | null;
  error: string | null;
  loading: boolean;
  summary: Awaited<ReturnType<typeof api.documentSummary>> | null;
  summaryLoading: boolean;
};

const tokenKey = "knowledge.access_token";

function viewFromPath(path: string): View {
  if (path === "/documents") return "documents";
  if (path === "/chat") return "chat";
  if (path === "/analytics") return "analytics";
  if (path === "/settings") return "settings";
  return "overview";
}

function pathForView(view: View) {
  return view === "overview" ? "/" : `/${view}`;
}

function isAuthPath(path: string) {
  return path === "/login" || path === "/register";
}

function isAppPath(path: string) {
  return ["/", "/documents", "/chat", "/analytics", "/settings"].includes(path);
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(new Date(value));
}

function formatSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function initials(name: string) {
  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong. Please try again.";
}

function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem(tokenKey));
  const [user, setUser] = useState<User | null>(null);
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [documentCount, setDocumentCount] = useState(0);
  const [searchTotal, setSearchTotal] = useState(0);
  const [searchPage, setSearchPage] = useState(1);
  const [view, setView] = useState<View>(() => viewFromPath(window.location.pathname));
  const [isLoading, setIsLoading] = useState(Boolean(sessionStorage.getItem(tokenKey)));
  const [isSearching, setIsSearching] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [preview, setPreview] = useState<Preview | null>(null);
  const [query, setQuery] = useState("");
  const [fileType, setFileType] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [category, setCategory] = useState("");
  const [department, setDepartment] = useState("");
  const [ownerId, setOwnerId] = useState("");
  const [sortBy, setSortBy] = useState<"name" | "type" | "size" | "created_at">("created_at");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("desc");
  const [adminUsers, setAdminUsers] = useState<User[]>([]);
  const [notifications, setNotifications] = useState<ServerNotification[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [analytics, setAnalytics] = useState<AnalyticsOverview | null>(null);
  const [uploadCategory, setUploadCategory] = useState("");
  const [uploadDepartment, setUploadDepartment] = useState("");
  const [aiAvailable, setAiAvailable] = useState(false);
  const [authMode, setAuthMode] = useState<"login" | "register">(
    () => window.location.pathname === "/register" ? "register" : "login",
  );
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [showNotifications, setShowNotifications] = useState(false);
  const [authName, setAuthName] = useState("");
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);

  function navigate(nextView: View) {
    const path = pathForView(nextView);
    if (window.location.pathname !== path) {
      window.history.pushState(null, "", path);
    }
    setView(nextView);
    setShowNotifications(false);
  }

  function navigateAuth(mode: "login" | "register") {
    const path = `/${mode}`;
    if (window.location.pathname !== path) {
      window.history.pushState(null, "", path);
    }
    setAuthMode(mode);
  }

  function signOut(message = "", revoke = true) {
    const activeToken = token;
    sessionStorage.removeItem(tokenKey);
    setToken(null);
    setUser(null);
    setDocuments([]);
    setPreview(null);
    setError(message);
    setNotice("");
    setView("overview");
    window.history.replaceState(null, "", "/login");
    if (activeToken && revoke) {
      void api.logout(activeToken).catch(() => {
        setNotice("Signed out in this browser, but the server could not confirm token revocation.");
      });
    }
  }

  function handleError(caught: unknown) {
    if (caught instanceof ApiError && caught.status === 401) {
      signOut("Your session has expired. Please sign in again.", false);
      return;
    }
    setError(errorMessage(caught));
  }

  useEffect(() => {
    const path = window.location.pathname;
    if (!token && !isAuthPath(path)) {
      window.history.replaceState(null, "", "/login");
      setAuthMode("login");
    } else if (token && isAuthPath(path)) {
      window.history.replaceState(null, "", "/");
      setView("overview");
    } else if (token && !isAppPath(path)) {
      window.history.replaceState(null, "", "/");
      setView("overview");
    } else if (!token) {
      setAuthMode(path === "/register" ? "register" : "login");
    } else {
      setView(viewFromPath(path));
    }
  }, [token]);

  useEffect(() => {
    if (!token || !user) return;
    let active = true;
    const timer = window.setTimeout(() => {
      setIsSearching(true);
      api.searchDocuments(token, {
        q: query.trim() || undefined,
        file_type: fileType || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        category: category.trim() || undefined,
        department: department.trim() || undefined,
        user_id: ownerId || undefined,
        sort_by: sortBy,
        order: sortOrder,
        page: view === "overview" ? 1 : searchPage,
        page_size: view === "overview" ? 5 : 20,
      })
        .then((result) => {
          if (!active) return;
          setDocuments(result.items);
          setSearchTotal(result.total);
        })
        .catch((caught: unknown) => {
          if (active) handleError(caught);
        })
        .finally(() => {
          if (active) setIsSearching(false);
        });
    }, 250);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [
    token,
    user,
    view,
    query,
    fileType,
    dateFrom,
    dateTo,
    category,
    department,
    ownerId,
    sortBy,
    sortOrder,
    searchPage,
  ]);

  useEffect(() => {
    if (!token) return;
    const timer = window.setInterval(() => {
      void refreshNotifications(token).catch((caught: unknown) => handleError(caught));
    }, 30_000);
    return () => window.clearInterval(timer);
  }, [token]);

  const hasProcessingDocuments = documents.some(
    (document) => document.processing_status === "processing",
  );
  useEffect(() => {
    if (!token || !hasProcessingDocuments) return;
    const timer = window.setInterval(() => {
      void api.searchDocuments(token, {
        q: query.trim() || undefined,
        file_type: fileType || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        category: category.trim() || undefined,
        department: department.trim() || undefined,
        user_id: ownerId || undefined,
        sort_by: sortBy,
        order: sortOrder,
        page: view === "overview" ? 1 : searchPage,
        page_size: view === "overview" ? 5 : 20,
      })
        .then((result) => {
          setDocuments(result.items);
          setSearchTotal(result.total);
        })
        .catch((caught: unknown) => handleError(caught));
    }, 2500);
    return () => window.clearInterval(timer);
  }, [
    token,
    hasProcessingDocuments,
    query,
    fileType,
    dateFrom,
    dateTo,
    category,
    department,
    ownerId,
    sortBy,
    sortOrder,
    view,
    searchPage,
  ]);

  useEffect(() => {
    function handleHistoryNavigation() {
      const path = window.location.pathname;
      if (!token) {
        if (!isAuthPath(path)) {
          window.history.replaceState(null, "", "/login");
          setAuthMode("login");
        } else {
          setAuthMode(path === "/register" ? "register" : "login");
        }
      } else if (isAuthPath(path)) {
        window.history.replaceState(null, "", "/");
        setView("overview");
      } else if (!isAppPath(path)) {
        window.history.replaceState(null, "", "/");
        setView("overview");
      } else {
        setView(viewFromPath(path));
      }
    }

    window.addEventListener("popstate", handleHistoryNavigation);
    return () => window.removeEventListener("popstate", handleHistoryNavigation);
  }, [token]);

  useEffect(() => {
    if (!token) {
      setIsLoading(false);
      return;
    }

    let active = true;
    setIsLoading(true);
    Promise.all([
      api.currentUser(token),
      api.analytics(token, 30),
      api.notifications(token),
      api.healthFeatures(),
    ])
      .then(([currentUser, metrics, notificationData, features]) => {
        if (!active) return;
        setUser(currentUser);
        setAnalytics(metrics);
        setDocumentCount(metrics.total_documents);
        setNotifications(notificationData.items);
        setUnreadCount(notificationData.unread_count);
        setAiAvailable(features.chat_enabled);
        setError("");
        if (currentUser.role === "admin") {
          void api.users(token)
            .then((items) => {
              if (active) setAdminUsers(items);
            })
            .catch((caught: unknown) => {
              if (active) handleError(caught);
            });
        }
      })
      .catch((caught: unknown) => {
        if (!active) return;
        handleError(caught);
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });

    return () => {
      active = false;
    };
  }, [token]);

  const completedCount = analytics?.processing.success_count ?? 0;
  const needsAttention = analytics?.processing.failure_count ?? 0;
  const processingNotifications = notifications.slice(0, 8);
  const recentDocuments = view === "overview" ? documents.slice(0, 5) : documents;
  const filteredDocuments = documents;

  async function refreshDocuments(accessToken: string, page = searchPage) {
    const result = await api.searchDocuments(accessToken, {
      q: query.trim() || undefined,
      file_type: fileType || undefined,
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
      category: category.trim() || undefined,
      department: department.trim() || undefined,
      user_id: ownerId || undefined,
      sort_by: sortBy,
      order: sortOrder,
      page: view === "overview" ? 1 : page,
      page_size: view === "overview" ? 5 : 20,
    });
    setDocuments(result.items);
    setSearchTotal(result.total);
  }

  async function refreshAnalytics(accessToken: string) {
    const result = await api.analytics(accessToken, 30);
    setAnalytics(result);
    setDocumentCount(result.total_documents);
  }

  async function refreshNotifications(accessToken: string) {
    const result = await api.notifications(accessToken);
    setNotifications(result.items);
    setUnreadCount(result.unread_count);
  }

  async function handleAuthSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    setIsSubmitting(true);

    try {
      if (authMode === "register") {
        await api.register(authName.trim(), authEmail.trim(), authPassword);
      }
      const session = await api.login(authEmail.trim(), authPassword);
      sessionStorage.setItem(tokenKey, session.access_token);
      setToken(session.access_token);
      setAuthPassword("");
      setNotice(authMode === "register" ? "Your workspace is ready." : "");
    } catch (caught) {
      handleError(caught);
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleUpload(file?: File) {
    if (!file || !token) return;
    setError("");
    setNotice("");
    setIsUploading(true);

    try {
      const result = await api.upload(
        token,
        file,
        uploadCategory.trim() || undefined,
        uploadDepartment.trim() || undefined,
      );
      await Promise.all([
        refreshDocuments(token, 1),
        refreshAnalytics(token),
        refreshNotifications(token),
      ]);
      setSearchPage(1);
      setNotice(
        result.processing_status === "completed"
          ? result.embedding_status === "completed"
            ? `${file.name} is ready to search and read.`
            : `${file.name} is ready to read; search indexing is ${result.embedding_status}.`
          : result.processing_status === "processing"
            ? `${file.name} was uploaded and is being processed.`
            : `${file.name} uploaded, but text extraction failed.`,
      );
    } catch (caught) {
      handleError(caught);
    } finally {
      setIsUploading(false);
      if (fileInput.current) fileInput.current.value = "";
    }
  }

  async function openPreview(document: DocumentRecord) {
    setError("");
    setPreview({
      document,
      text: null,
      error: null,
      loading: false,
      summary: null,
      summaryLoading: false,
    });
    if (document.processing_status !== "completed") {
      setPreview({
        document,
        text: null,
        error:
          document.processing_error ||
          `Text is unavailable while processing is ${document.processing_status}.`,
        loading: false,
        summary: null,
        summaryLoading: false,
      });
      return;
    }

    setPreview({
      document,
      text: null,
      error: null,
      loading: true,
      summary: null,
      summaryLoading: false,
    });
    try {
      const result = await api.documentText(token!, document.id);
      setPreview({
        document,
        text: result.extracted_text,
        error: null,
        loading: false,
        summary: null,
        summaryLoading: false,
      });
    } catch (caught) {
      const message = errorMessage(caught);
      setPreview({
        document,
        text: null,
        error: message,
        loading: false,
        summary: null,
        summaryLoading: false,
      });
      if (caught instanceof ApiError && caught.status === 401) handleError(caught);
    }
  }

  async function handleDownload(document: DocumentRecord) {
    if (!token) return;
    setError("");
    try {
      const blob = await api.download(token, document.id);
      const url = URL.createObjectURL(blob);
      const anchor = window.document.createElement("a");
      anchor.href = url;
      anchor.download = document.original_filename;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (caught) {
      handleError(caught);
    }
  }

  async function handleSummary(summaryType: "short" | "detailed") {
    if (!token || !preview) return;
    setPreview((current) => current && { ...current, summaryLoading: true, error: null });
    try {
      const summary = await api.documentSummary(token, preview.document.id, summaryType);
      setPreview((current) => current && { ...current, summary, summaryLoading: false });
    } catch (caught) {
      handleError(caught);
      setPreview((current) => current && {
        ...current,
        error: errorMessage(caught),
        summaryLoading: false,
      });
    }
  }

  async function handleReindex(document: DocumentRecord) {
    if (!token) return;
    setError("");
    try {
      const result = await api.reindexDocument(token, document.id);
      await Promise.all([
        refreshDocuments(token),
        refreshAnalytics(token),
      ]);
      setNotice(`${document.original_filename}: indexed ${result.indexed_chunks} chunks.`);
    } catch (caught) {
      handleError(caught);
    }
  }

  async function openSource(source: ChatSource) {
    if (!token) return;
    const existing = documents.find((document) => document.id === source.document_id);
    try {
      const document = existing ?? await api.document(token, source.document_id);
      await openPreview(document);
    } catch (caught) {
      handleError(caught);
    }
  }

  async function handleNotificationClick(notification: ServerNotification) {
    if (!token) return;
    try {
      if (!notification.is_read) {
        await api.markNotificationRead(token, notification.id);
        setNotifications((current) => current.map((item) =>
          item.id === notification.id ? { ...item, is_read: true } : item,
        ));
        setUnreadCount((count) => Math.max(0, count - 1));
      }
      setShowNotifications(false);
      navigate("documents");
    } catch (caught) {
      handleError(caught);
    }
  }

  async function markAllNotificationsRead() {
    if (!token) return;
    try {
      await api.markAllNotificationsRead(token);
      setNotifications((current) => current.map((item) => ({ ...item, is_read: true })));
      setUnreadCount(0);
    } catch (caught) {
      handleError(caught);
    }
  }

  async function handleDelete(document: DocumentRecord) {
    if (!token || !window.confirm(`Delete "${document.original_filename}"?`)) return;
    setError("");
    setNotice("");
    try {
      await api.deleteDocument(token, document.id);
      await Promise.all([
        refreshDocuments(token),
        api.analytics(token, 30).then(setAnalytics),
        refreshNotifications(token),
      ]);
      if (preview?.document.id === document.id) setPreview(null);
      setNotice(`${document.original_filename} was deleted.`);
    } catch (caught) {
      handleError(caught);
    }
  }

  if (!token) {
    return (
      <main className="auth-page">
        <section className="auth-card" aria-labelledby="auth-title">
          <div className="brand-lockup">
            <span className="brand-mark">K</span>
            <span>Knowledge</span>
          </div>
          <div className="auth-intro">
            <span className="eyebrow">YOUR COMPANY KNOWLEDGE, IN ONE PLACE</span>
            <h1 id="auth-title">
              {authMode === "login" ? "Welcome back." : "Create your workspace."}
            </h1>
            <p>
              {authMode === "login"
                ? "Sign in to find and manage your team's documents."
                : "Start organizing your team's trusted knowledge."}
            </p>
          </div>
          {error && <div className="alert alert-error" role="alert">{error}</div>}
          {notice && <div className="alert alert-success" role="status">{notice}</div>}
          <form className="auth-form" onSubmit={handleAuthSubmit}>
            {authMode === "register" && (
              <label>
                Full name
                <input
                  autoComplete="name"
                  minLength={2}
                  maxLength={100}
                  onChange={(event) => setAuthName(event.target.value)}
                  required
                  value={authName}
                />
              </label>
            )}
            <label>
              Work email
              <input
                autoComplete="email"
                onChange={(event) => setAuthEmail(event.target.value)}
                required
                type="email"
                value={authEmail}
              />
            </label>
            <label>
              Password
              <input
                autoComplete={authMode === "login" ? "current-password" : "new-password"}
                minLength={8}
                onChange={(event) => setAuthPassword(event.target.value)}
                required
                type="password"
                value={authPassword}
              />
            </label>
            <button className="button button-primary button-wide" disabled={isSubmitting}>
              {isSubmitting
                ? "Please wait…"
                : authMode === "login"
                  ? "Sign in"
                  : "Create account"}
            </button>
          </form>
          <p className="auth-switch">
            {authMode === "login" ? "New to Knowledge?" : "Already have an account?"}{" "}
            <button
              className="text-button"
              onClick={() => {
                navigateAuth(authMode === "login" ? "register" : "login");
                setError("");
                setNotice("");
              }}
              type="button"
            >
              {authMode === "login" ? "Create an account" : "Sign in"}
            </button>
          </p>
          <p className="auth-footnote">Private by default. Only you and your workspace admins can access your files.</p>
        </section>
        <aside className="auth-art" aria-label="Organized company knowledge">
          <div className="art-orbit orbit-one" />
          <div className="art-orbit orbit-two" />
          <div className="art-note note-one"><span className="note-icon note-lilac">P</span><span><b>People handbook</b><small>Updated 2 days ago</small></span><i className="status-dot" /></div>
          <div className="art-note note-two"><span className="note-icon note-green">Q</span><span><b>Quarterly strategy</b><small>12 pages · PDF</small></span></div>
          <div className="art-center"><span className="brand-mark brand-mark-large">K</span><span className="art-spark">✦</span></div>
          <div className="art-caption"><span className="eyebrow">A BETTER WAY TO WORK</span><h2>Every answer<br />starts with what<br />your team knows.</h2><p>Bring your company's documents together in a secure, searchable workspace.</p></div>
        </aside>
      </main>
    );
  }

  if (isLoading || !user) {
    return <main className="loading-screen"><span className="brand-mark">K</span><p>Opening your workspace…</p></main>;
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand-lockup" href="/" onClick={(event) => { event.preventDefault(); navigate("overview"); }}>
          <span className="brand-mark">K</span><span>Knowledge</span>
        </a>
        <div className="workspace-label">WORKSPACE</div>
        <nav className="primary-nav" aria-label="Main navigation">
          <button className={view === "overview" ? "nav-link active" : "nav-link"} aria-current={view === "overview" ? "page" : undefined} onClick={() => navigate("overview")}>
            <span className="nav-icon">⌂</span> Overview
          </button>
          <button className={view === "documents" ? "nav-link active" : "nav-link"} aria-current={view === "documents" ? "page" : undefined} onClick={() => navigate("documents")}>
            <span className="nav-icon">▤</span> Documents <span className="nav-count">{documentCount}</span>
          </button>
          <button className={view === "chat" ? "nav-link active" : "nav-link"} aria-current={view === "chat" ? "page" : undefined} onClick={() => navigate("chat")}>
            <span className="nav-icon">✦</span> AI assistant
          </button>
          <button className={view === "analytics" ? "nav-link active" : "nav-link"} aria-current={view === "analytics" ? "page" : undefined} onClick={() => navigate("analytics")}>
            <span className="nav-icon">▥</span> Analytics
          </button>
          <button className={view === "settings" ? "nav-link active" : "nav-link"} aria-current={view === "settings" ? "page" : undefined} onClick={() => navigate("settings")}>
            <span className="nav-icon">⚙</span> Account settings
          </button>
        </nav>
        <div className="sidebar-bottom">
          <div className="security-note"><span className="security-icon">✓</span><span><b>Your files stay yours</b><small>Access is permission-protected</small></span></div>
          <button className="profile-button" onClick={() => navigate("settings")}>
            <span className="avatar">{initials(user.full_name)}</span>
            <span className="profile-copy"><b>{user.full_name}</b><small>{user.role}</small></span>
            <span className="profile-menu">···</span>
          </button>
        </div>
      </aside>

      <div className="main-column">
        <header className="topbar">
          <div className="breadcrumb"><span>Workspace</span><span className="breadcrumb-separator">/</span><b>{view === "overview" ? "Overview" : view === "documents" ? "Documents" : view === "chat" ? "AI assistant" : view === "analytics" ? "Analytics" : "Account settings"}</b></div>
          <div className="topbar-actions">
            <span className="role-pill">{user.role === "admin" ? "Administrator" : "Employee"} workspace</span>
            <div className="notification-wrap">
              <button
                className="notification-button"
                type="button"
                aria-label={`Notifications${unreadCount ? `, ${unreadCount} unread` : ""}`}
                aria-expanded={showNotifications}
                aria-controls="processing-notifications"
                onClick={() => setShowNotifications((shown) => !shown)}
              >
                <span aria-hidden="true">🔔</span>
                {unreadCount > 0 && (
                  <span className="notification-count">{unreadCount}</span>
                )}
              </button>
              {showNotifications && (
                <section
                  className="notification-panel"
                  id="processing-notifications"
                  aria-label="Processing notifications"
                >
                  <div className="notification-panel-heading">
                    <b>Notifications</b>
                    <div className="notification-panel-actions">
                      {unreadCount > 0 && <button type="button" className="text-button" onClick={() => void markAllNotificationsRead()}>Mark all read</button>}
                      <button type="button" className="text-button" onClick={() => setShowNotifications(false)} aria-label="Close notifications">×</button>
                    </div>
                  </div>
                  {processingNotifications.length === 0 ? (
                    <p className="notification-empty">You're all caught up.</p>
                  ) : (
                    <ul>
                      {processingNotifications.map((notification) => (
                        <li className={notification.is_read ? "notification-read" : "notification-unread"} key={notification.id}>
                          <button
                            type="button"
                            onClick={() => void handleNotificationClick(notification)}
                          >
                            <span className="notification-kind">{notification.kind.replaceAll("_", " ")}</span>
                            <span>{notification.message}</span>
                            <small>{formatDate(notification.created_at)}</small>
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </section>
              )}
            </div>
            <button className="avatar avatar-small" title="Account settings" aria-label="Account settings" onClick={() => navigate("settings")}>{initials(user.full_name)}</button>
          </div>
        </header>

        <main className="page-content">
          {error && <div className="alert alert-error page-alert" role="alert">{error}<button onClick={() => setError("")} aria-label="Dismiss error">×</button></div>}
          {notice && <div className="alert alert-success page-alert" role="status">{notice}<button onClick={() => setNotice("")} aria-label="Dismiss notification">×</button></div>}

          {view === "overview" && (
            <>
              <section className="welcome-row">
                <div><span className="eyebrow">YOUR KNOWLEDGE SPACE</span><h1>Good to see you, {user.full_name.split(" ")[0]}.</h1><p>Keep your team's knowledge organized and within reach.</p></div>
                <button className="button button-primary" onClick={() => fileInput.current?.click()} disabled={isUploading}><span className="button-plus">+</span>{isUploading ? "Uploading…" : "Upload a document"}</button>
              </section>
              <input ref={fileInput} className="visually-hidden" type="file" accept=".pdf,.docx,.txt,.xlsx,.csv" onChange={(event) => void handleUpload(event.target.files?.[0])} />
              <section className="metrics-grid" aria-label="Document summary">
                <article className="metric-card"><div className="metric-top"><span className="metric-icon metric-icon-blue">▤</span><span className="metric-trend">IN YOUR SPACE</span></div><strong>{documentCount}</strong><span className="metric-label">Total documents</span><div className="metric-footer">PDF, Word, text and spreadsheet files</div></article>
                <article className="metric-card"><div className="metric-top"><span className="metric-icon metric-icon-green">✓</span><span className="metric-trend">READY TO READ</span></div><strong>{completedCount}</strong><span className="metric-label">Processed</span><div className="metric-footer">Text extracted successfully</div></article>
                <article className="metric-card"><div className="metric-top"><span className="metric-icon metric-icon-amber">↻</span><span className="metric-trend">NEEDS ATTENTION</span></div><strong>{needsAttention}</strong><span className="metric-label">Processing issues</span><div className="metric-footer">Review extraction status</div></article>
              </section>
              <section className="analytics-placeholder analytics-summary" aria-labelledby="analytics-title">
                <div>
                  <span className="eyebrow">WORKSPACE INSIGHTS</span>
                  <h2 id="analytics-title">Knowledge pipeline health</h2>
                  <p>
                    {analytics?.embedding.indexed_count ?? 0} documents indexed · {analytics?.ocr_documents ?? 0} OCR documents · {analytics?.chat_messages ?? 0} AI chat messages
                  </p>
                </div>
                <button className="text-button" onClick={() => navigate("analytics")}>View analytics →</button>
              </section>
              <section className="content-card recent-card">
                <div className="section-heading"><div><span className="eyebrow">YOUR LIBRARY</span><h2>Recent documents</h2></div><button className="text-button" onClick={() => navigate("documents")}>View all <span aria-hidden="true">→</span></button></div>
                {recentDocuments.length === 0 ? <EmptyState onUpload={() => fileInput.current?.click()} /> : <DocumentList documents={recentDocuments} onPreview={openPreview} onDownload={handleDownload} onDelete={handleDelete} onIndex={handleReindex} />}
              </section>
              <section className="upload-hint"><div className="hint-mark">✦</div><div><b>Make knowledge easier to find</b><p>Upload a policy, guide or report. Extracted text is searchable, and grounded AI answers are available when enabled.</p></div><button className="button button-secondary" onClick={() => fileInput.current?.click()}>Choose a file</button></section>
            </>
          )}

          {view === "documents" && (
            <>
              <section className="welcome-row">
                <div><span className="eyebrow">YOUR LIBRARY</span><h1>Documents</h1><p>Upload and manage your team's source files.</p></div>
                <button className="button button-primary" onClick={() => fileInput.current?.click()} disabled={isUploading}><span className="button-plus">+</span>{isUploading ? "Uploading…" : "Upload a document"}</button>
              </section>
              <input ref={fileInput} className="visually-hidden" type="file" accept=".pdf,.docx,.txt,.xlsx,.csv" onChange={(event) => void handleUpload(event.target.files?.[0])} />
              <section className="upload-metadata" aria-label="Document metadata">
                <label>Category <input maxLength={100} onChange={(event) => setUploadCategory(event.target.value)} placeholder="e.g. Policy" value={uploadCategory} /></label>
                <label>Department <input maxLength={100} onChange={(event) => setUploadDepartment(event.target.value)} placeholder="e.g. People" value={uploadDepartment} /></label>
              </section>
              <section className="content-card library-card">
                <div className="library-toolbar">
                  <div><h2>All documents <span className="subtle-count">{searchTotal}</span></h2><p>Search names and extracted content, then refine your results.</p></div>
                  <label className="search-field"><span aria-hidden="true">⌕</span><input aria-label="Search document names and content" onChange={(event) => { setQuery(event.target.value); setSearchPage(1); }} placeholder="Search names and content" value={query} /></label>
                </div>
                <form className="document-filters" onSubmit={(event) => { event.preventDefault(); setSearchPage(1); }}>
                  <label>File type<select value={fileType} onChange={(event) => { setFileType(event.target.value); setSearchPage(1); }}><option value="">All types</option><option value="pdf">PDF</option><option value="docx">DOCX</option><option value="txt">TXT</option><option value="xlsx">XLSX</option><option value="csv">CSV</option></select></label>
                  <label>From<input type="date" value={dateFrom} onChange={(event) => { setDateFrom(event.target.value); setSearchPage(1); }} /></label>
                  <label>To<input type="date" value={dateTo} onChange={(event) => { setDateTo(event.target.value); setSearchPage(1); }} /></label>
                  <label>Category<input maxLength={100} value={category} onChange={(event) => { setCategory(event.target.value); setSearchPage(1); }} /></label>
                  <label>Department<input maxLength={100} value={department} onChange={(event) => { setDepartment(event.target.value); setSearchPage(1); }} /></label>
                  {user.role === "admin" && <label>Uploaded by<select value={ownerId} onChange={(event) => { setOwnerId(event.target.value); setSearchPage(1); }}><option value="">All users</option>{adminUsers.map((item) => <option key={item.id} value={item.id}>{item.full_name}</option>)}</select></label>}
                  <label>Sort by<select value={sortBy} onChange={(event) => setSortBy(event.target.value as typeof sortBy)}><option value="created_at">Upload date</option><option value="name">Name</option><option value="type">File type</option><option value="size">File size</option></select></label>
                  <label>Order<select value={sortOrder} onChange={(event) => setSortOrder(event.target.value as typeof sortOrder)}><option value="desc">Descending</option><option value="asc">Ascending</option></select></label>
                </form>
                {isSearching && <p className="search-progress" role="status">Searching…</p>}
                {filteredDocuments.length === 0 ? <EmptyState onUpload={() => fileInput.current?.click()} isSearch={Boolean(query || fileType || dateFrom || dateTo || category || department || ownerId)} /> : <DocumentList documents={filteredDocuments} onPreview={openPreview} onDownload={handleDownload} onDelete={handleDelete} onIndex={handleReindex} />}
                {searchTotal > 20 && <nav className="pagination" aria-label="Document result pages"><button className="button button-secondary" disabled={searchPage <= 1} onClick={() => setSearchPage((page) => page - 1)}>Previous</button><span>Page {searchPage} of {Math.ceil(searchTotal / 20)}</span><button className="button button-secondary" disabled={searchPage >= Math.ceil(searchTotal / 20)} onClick={() => setSearchPage((page) => page + 1)}>Next</button></nav>}
              </section>
            </>
          )}

          {view === "chat" && (
            <ChatWorkspace token={token} documents={documents} enabled={aiAvailable} onOpenSource={(source) => void openSource(source)} />
          )}

          {view === "analytics" && <AnalyticsWorkspace token={token} />}

          {view === "settings" && (
            <section className="settings-page">
              <div className="welcome-row"><div><span className="eyebrow">PREFERENCES</span><h1>Account settings</h1><p>Your profile and workspace access.</p></div></div>
              <article className="content-card settings-card">
                <div className="settings-profile"><span className="avatar avatar-large">{initials(user.full_name)}</span><div><h2>{user.full_name}</h2><p>{user.email}</p></div></div>
                <div className="settings-divider" />
                <dl className="settings-list"><div><dt>Full name</dt><dd>{user.full_name}</dd></div><div><dt>Email address</dt><dd>{user.email}</dd></div><div><dt>Workspace role</dt><dd><span className="role-pill">{user.role}</span></dd></div><div><dt>Member since</dt><dd>{formatDate(user.created_at)}</dd></div></dl>
                <div className="settings-divider" />
                <div className="session-row"><div><b>Current session</b><p>This sign-in is stored for this browser tab only. Signing out revokes the access token.</p></div><button className="button button-secondary" onClick={() => signOut()}>Sign out</button></div>
              </article>
            </section>
          )}
        </main>
        <footer className="page-footer"><span>Knowledge workspace</span><span>Private documents · Secure access</span></footer>
      </div>

      {preview && (
        <div className="dialog-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setPreview(null); }}>
          <section className="preview-dialog" role="dialog" aria-modal="true" aria-labelledby="preview-title">
            <div className="preview-header"><div className="file-icon file-icon-large">{preview.document.file_type.toUpperCase().slice(0, 3)}</div><div className="preview-heading"><span className={`status-badge status-${preview.document.processing_status}`}>{preview.document.processing_status}</span><h2 id="preview-title">{preview.document.original_filename}</h2><p>{formatSize(preview.document.file_size)} · Added {formatDate(preview.document.created_at)}</p></div><button className="icon-button close-button" onClick={() => setPreview(null)} aria-label="Close preview">×</button></div>
            <div className="preview-body">{preview.loading ? <div className="preview-loading">Loading extracted text…</div> : preview.error ? <div className="preview-message"><span className="empty-icon">!</span><b>Text isn't available yet</b><p>{preview.error}</p></div> : <pre>{preview.text}</pre>}</div>
            {preview.document.processing_status === "completed" && (
              <section className="summary-panel" aria-label="AI document summary">
                <div className="summary-actions">
                  <b>AI summary</b>
                  <button className="button button-secondary" disabled={!aiAvailable || preview.summaryLoading} onClick={() => void handleSummary("short")}>Short</button>
                  <button className="button button-secondary" disabled={!aiAvailable || preview.summaryLoading} onClick={() => void handleSummary("detailed")}>Detailed</button>
                </div>
                {!aiAvailable && <p className="feature-muted">Configure AI_ENABLED and OPENAI_API_KEY to generate summaries.</p>}
                {preview.summaryLoading && <p role="status">Summarizing document sections…</p>}
                {preview.summary && (
                  <div className="summary-result">
                    <p>{preview.summary.summary}</p>
                    <ul>{preview.summary.key_points.map((point, index) => <li key={`${index}-${point}`}>{point}</li>)}</ul>
                    <small>{preview.summary.sources.length} source chunks · {preview.summary.cached ? "cached" : "generated"}</small>
                  </div>
                )}
              </section>
            )}
            <div className="preview-footer"><button className="button button-secondary" onClick={() => void handleDownload(preview.document)}>Download original</button><button className="button button-danger" onClick={() => void handleDelete(preview.document)}>Delete document</button></div>
          </section>
        </div>
      )}
    </div>
  );
}

function EmptyState({ onUpload, isSearch = false }: { onUpload: () => void; isSearch?: boolean }) {
  return (
    <div className="empty-state">
      <span className="empty-icon">{isSearch ? "⌕" : "▤"}</span>
      <h3>{isSearch ? "No matching documents" : "Your library is ready"}</h3>
      <p>{isSearch ? "Try a different search term." : "Upload a PDF, DOCX, TXT, CSV or XLSX file to get started."}</p>
      {!isSearch && <button className="button button-secondary" onClick={onUpload}>Choose your first file</button>}
    </div>
  );
}

function DocumentList({
  documents,
  onPreview,
  onDownload,
  onDelete,
  onIndex,
}: {
  documents: DocumentRecord[];
  onPreview: (document: DocumentRecord) => void;
  onDownload: (document: DocumentRecord) => void;
  onDelete: (document: DocumentRecord) => void;
  onIndex: (document: DocumentRecord) => void;
}) {
  return (
    <div className="document-list">
      <div className="document-list-heading"><span>Name</span><span>Added</span><span>Status</span><span>Size</span><span aria-label="Actions" /></div>
      {documents.map((document) => (
        <article className="document-row" key={document.id}>
          <button className="document-name" onClick={() => onPreview(document)}>
            <span className={`file-icon file-icon-${document.file_type}`}>{document.file_type.slice(0, 3).toUpperCase()}</span>
            <span className="document-copy"><b>{document.original_filename}</b><small>{document.file_type.toUpperCase()} document</small></span>
          </button>
          <span className="document-date">{formatDate(document.created_at)}</span>
          <span className="document-statuses">
            <span className={`status-badge status-${document.processing_status}`}><i />{document.processing_status}</span>
            <small className={`embedding-state status-${document.embedding_status ?? "pending"}`}>
              Search: {document.embedding_status ?? "pending"}
            </small>
          </span>
          <span className="document-size">{formatSize(document.file_size)}</span>
          <span className="document-actions">
            {document.processing_status === "completed" && document.embedding_status !== "completed" && <button className="icon-button" title="Retry search indexing" aria-label={`Retry indexing ${document.original_filename}`} onClick={() => void onIndex(document)}>↻</button>}
            <button className="icon-button" title="Download document" aria-label={`Download ${document.original_filename}`} onClick={() => void onDownload(document)}>↓</button>
            <button className="icon-button" title="Delete document" aria-label={`Delete ${document.original_filename}`} onClick={() => void onDelete(document)}>×</button>
          </span>
        </article>
      ))}
    </div>
  );
}

export default App;
