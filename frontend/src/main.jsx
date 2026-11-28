import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

async function api(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const csrfToken = document.cookie
    .split("; ")
    .find((item) => item.startsWith("csrftoken="))
    ?.split("=")[1];
  const response = await fetch(path, {
    credentials: "include",
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...(!["GET", "HEAD", "OPTIONS"].includes(method) && csrfToken
        ? { "X-CSRFToken": csrfToken }
        : {}),
      ...(options.headers || {}),
    },
    ...options,
  });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      detail = body.detail || detail;
    } catch {}
    throw new Error(detail);
  }
  if (response.status === 204) return null;
  return response.json();
}

function App() {
  const [user, setUser] = useState(null);
  const [articles, setArticles] = useState([]);
  const [sections, setSections] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [team, setTeam] = useState({ users: [], promotions: [] });
  const [selectedArticle, setSelectedArticle] = useState(null);
  const [comments, setComments] = useState([]);
  const [page, setPage] = useState("overview");
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState("login");

  async function loadWorkspace() {
    const [me, articleRows, sectionRows] = await Promise.all([
      api("/api/auth/me/"),
      api("/api/articles/"),
      api("/api/sections/"),
    ]);
    setUser(me);
    setArticles(articleRows);
    setSections(sectionRows);
    if (me.is_editor) {
      const [inbox, directory] = await Promise.all([
        api("/api/auth/notifications/"),
        api("/api/auth/team/"),
      ]);
      setNotifications(inbox);
      setTeam(directory);
    }
  }

  useEffect(() => {
    loadWorkspace().catch((err) => {
      setUser(null);
      if (!err.message.toLowerCase().includes("authentication credentials were not provided")) {
        setError(err.message);
      }
    });
  }, []);

  async function submitAuth(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setError("");
    setBusy(true);
    try {
      if (mode === "login") {
        await api("/api/auth/login/", {
          method: "POST",
          body: JSON.stringify({ email: form.get("email"), password: form.get("password") }),
        });
      } else {
        await api("/api/auth/signup/", {
          method: "POST",
          body: JSON.stringify({
            full_name: form.get("full_name"),
            email: form.get("email"),
            password: form.get("password"),
            password_confirm: form.get("password_confirm"),
          }),
        });
      }
      await loadWorkspace();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function run(action) {
    setError("");
    setBusy(true);
    try {
      await action();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function logout() {
    await run(async () => {
      await api("/api/auth/logout/", { method: "POST", body: "{}" });
      setUser(null);
      setPage("overview");
    });
  }

  async function openArticle(article) {
    await run(async () => {
      const [detail, thread] = await Promise.all([
        api(`/api/articles/${article.id}/`),
        api(`/api/articles/${article.id}/comments/`),
      ]);
      setSelectedArticle(detail);
      setComments(thread);
      setPage("article");
    });
  }

  async function refreshArticles() {
    setArticles(await api("/api/articles/"));
    if (selectedArticle) {
      setSelectedArticle(await api(`/api/articles/${selectedArticle.id}/`));
      setComments(await api(`/api/articles/${selectedArticle.id}/comments/`));
    }
  }

  async function markNotificationRead(notification) {
    await run(async () => {
      await api(`/api/auth/notifications/${notification.id}/read/`, { method: "POST" });
      setNotifications((items) =>
        items.map((item) =>
          item.id === notification.id ? { ...item, read_at: new Date().toISOString() } : item,
        ),
      );
    });
  }

  async function loadNotifications() {
    await run(async () => {
      setNotifications(await api("/api/auth/notifications/"));
      setPage("inbox");
    });
  }

  async function downloadCalendar() {
    await run(async () => {
      const response = await fetch("/api/articles/calendar.csv", { credentials: "include" });
      if (!response.ok) throw new Error(`Calendar export failed (${response.status})`);
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "editorial-calendar.csv";
      link.click();
      URL.revokeObjectURL(url);
    });
  }

  async function showTeam() {
    await run(async () => {
      setTeam(await api("/api/auth/team/"));
      setPage("team");
    });
  }

  const visibleArticles = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    if (!normalized) return articles;
    return articles.filter((article) =>
      `${article.title} ${article.body} ${article.section.name}`.toLowerCase().includes(normalized),
    );
  }, [articles, query]);

  if (!user) {
    return (
      <main className="auth-shell">
        <section className="auth-card">
          <p className="eyebrow">Newsroom</p>
          <h1>Editorial Workflow</h1>
          <div className="tabs">
            <button className={mode === "login" ? "active" : ""} onClick={() => setMode("login")}>Sign in</button>
            <button className={mode === "signup" ? "active" : ""} onClick={() => setMode("signup")}>Create account</button>
          </div>
          <form onSubmit={submitAuth}>
            {mode === "signup" && <label>Full name<input name="full_name" required /></label>}
            <label>Email<input name="email" type="email" autoComplete="email" required /></label>
            <label>Password<input name="password" type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} required /></label>
            {mode === "signup" && <label>Confirm password<input name="password_confirm" type="password" autoComplete="new-password" required /></label>}
            {error && <p className="error" role="alert">{error}</p>}
            <button className="primary" type="submit" disabled={busy}>
              {busy ? "Please wait…" : mode === "login" ? "Sign in" : "Create writer account"}
            </button>
          </form>
        </section>
      </main>
    );
  }

  async function createArticle(event) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    await run(async () => {
      const article = await api("/api/articles/", {
        method: "POST",
        body: JSON.stringify({
          section_id: Number(data.get("section_id")),
          title: data.get("title"),
          body: data.get("body"),
        }),
      });
      await refreshArticles();
      await openArticle(article);
    });
  }

  async function createSection(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    await run(async () => {
      await api("/api/sections/", {
        method: "POST",
        body: JSON.stringify({
          name: data.get("name"),
          description: data.get("description"),
          owning_editor_id: Number(data.get("owning_editor_id")),
        }),
      });
      setSections(await api("/api/sections/"));
      form.reset();
    });
  }

  async function editArticle(event) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    await run(async () => {
      const article = await api(`/api/articles/${selectedArticle.id}/`, {
        method: "PATCH",
        body: JSON.stringify({ title: data.get("title"), body: data.get("body") }),
      });
      setSelectedArticle(article);
      await refreshArticles();
    });
  }

  async function articleAction(action, body = {}) {
    await run(async () => {
      const article = await api(`/api/articles/${selectedArticle.id}/${action}/`, {
        method: "POST",
        body: JSON.stringify(body),
      });
      setSelectedArticle(article);
      await refreshArticles();
    });
  }

  async function addComment(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    await run(async () => {
      await api(`/api/articles/${selectedArticle.id}/comments/`, {
        method: "POST",
        body: JSON.stringify({ body: data.get("body") }),
      });
      setComments(await api(`/api/articles/${selectedArticle.id}/comments/`));
      form.reset();
    });
  }

  async function requestPromotion(userId) {
    await run(async () => {
      await api(`/api/auth/team/${userId}/request-editor/`, { method: "POST", body: "{}" });
      setTeam(await api("/api/auth/team/"));
    });
  }

  async function approvePromotion(promotionId) {
    await run(async () => {
      await api(`/api/auth/team/promotions/${promotionId}/approve/`, { method: "POST", body: "{}" });
      setTeam(await api("/api/auth/team/"));
    });
  }

  const statusAction = (action, label) => (
    <button className="secondary" disabled={busy} onClick={() => articleAction(action)}>{label}</button>
  );

  return (
    <main className="shell">
      <nav className="topbar">
        <strong className="brand">Editorial Workflow</strong>
        <div className="nav-actions">
          <span className="user-label">{user.full_name} · {user.role}</span>
          <button onClick={logout} disabled={busy}>Sign out</button>
        </div>
      </nav>
      <section className="content">
        <div className="workspace-nav" aria-label="Workspace navigation">
          {[
            ["overview", "Overview"],
            ["articles", "Articles"],
            ["sections", "Sections"],
            ["inbox", "Inbox"],
          ].map(([key, label]) => (
            <button key={key} className={page === key ? "selected" : ""} onClick={() => key === "inbox" ? loadNotifications() : setPage(key)}>
              {label}{key === "inbox" && notifications.filter((item) => !item.read_at).length > 0 ? ` (${notifications.filter((item) => !item.read_at).length})` : ""}
            </button>
          ))}
          {user.is_editor && <button className={page === "team" ? "selected" : ""} onClick={showTeam}>Team</button>}
          {user.is_editor && <button className="csv-button" onClick={downloadCalendar}>Calendar CSV</button>}
        </div>

        {error && <p className="error banner" role="alert">{error}</p>}

        {page === "overview" && (
          <>
            <header className="page-heading">
              <div><p className="eyebrow">Workspace</p><h1>Newsroom overview</h1></div>
              <button className="primary compact" onClick={() => setPage("new-article")}>New article</button>
            </header>
            <div className="stats">
              <div className="panel stat"><span>Visible articles</span><strong>{articles.length}</strong></div>
              <div className="panel stat"><span>Active sections</span><strong>{sections.length}</strong></div>
              <div className="panel stat"><span>Drafts</span><strong>{articles.filter((item) => item.status === "draft").length}</strong></div>
            </div>
            <div className="grid">
              <article className="panel">
                <div className="panel-heading"><h2>Sections</h2><button className="text-button" onClick={() => setPage("sections")}>View all</button></div>
                {sections.length ? sections.slice(0, 5).map((section) => (
                  <div className="row" key={section.id}><strong>{section.name}</strong><span>{section.assigned_writers.length} writers</span></div>
                )) : <p className="muted">No active sections.</p>}
              </article>
              <article className="panel">
                <div className="panel-heading"><h2>Recent articles</h2><button className="text-button" onClick={() => setPage("articles")}>View all</button></div>
                {articles.slice(0, 6).map((article) => (
                  <div className="row" key={article.id}>
                    <button className="article-link" onClick={() => openArticle(article)}>{article.title}</button>
                    <span className={`status ${article.status}`}>{article.status.replace("_", " ")}</span>
                  </div>
                ))}
                {!articles.length && <p className="muted">No visible articles.</p>}
              </article>
            </div>
          </>
        )}

        {page === "articles" && (
          <>
            <header className="page-heading"><div><p className="eyebrow">Editorial desk</p><h1>Articles</h1></div><button className="primary compact" onClick={() => setPage("new-article")}>New article</button></header>
            <div className="panel">
              <label className="search-label">Search articles<input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Title, copy, or section" /></label>
              {visibleArticles.map((article) => (
                <div className="row article-row" key={article.id}>
                  <div><button className="article-link" onClick={() => openArticle(article)}>{article.title}</button><p className="meta">{article.section.name} · by {article.author.full_name}</p></div>
                  <span className={`status ${article.status}`}>{article.status.replace("_", " ")}</span>
                </div>
              ))}
              {!visibleArticles.length && <p className="muted">No matching articles.</p>}
            </div>
          </>
        )}

        {page === "new-article" && (
          <article className="panel form-panel">
            <button className="text-button" onClick={() => setPage("articles")}>← Back to articles</button>
            <h1>Draft an article</h1>
            <form onSubmit={createArticle}>
              <label>Section<select name="section_id" required defaultValue=""><option value="" disabled>Select a section</option>{sections.map((section) => <option key={section.id} value={section.id}>{section.name}</option>)}</select></label>
              <label>Headline<input name="title" maxLength="255" required /></label>
              <label>Article body<textarea name="body" rows="12" required /></label>
              <button className="primary compact" disabled={busy}>Save draft</button>
            </form>
          </article>
        )}

        {page === "article" && selectedArticle && (
          <article className="panel detail-panel">
            <button className="text-button" onClick={() => setPage("articles")}>← Back to articles</button>
            <div className="detail-heading"><div><p className="eyebrow">{selectedArticle.section.name} · {selectedArticle.status.replace("_", " ")}</p><h1>{selectedArticle.title}</h1><p className="meta">By {selectedArticle.author.full_name}</p></div></div>
            {(selectedArticle.status !== "published" && (user.is_editor || user.id === selectedArticle.author.id || selectedArticle.assigned_writers.some((writer) => writer.id === user.id))) && (
              <form className="edit-form" onSubmit={editArticle}>
                <label>Headline<input name="title" defaultValue={selectedArticle.title} maxLength="255" required /></label>
                <label>Article body<textarea name="body" rows="12" defaultValue={selectedArticle.body} required /></label>
                <button className="secondary" disabled={busy}>Save changes</button>
              </form>
            )}
            {selectedArticle.status === "published" && <div className="article-copy">{selectedArticle.body}</div>}
            <div className="detail-actions">
              {selectedArticle.status === "draft" && statusAction("submit", "Submit for review")}
              {user.is_editor && selectedArticle.status === "in_review" && statusAction("approve", "Approve")}
              {user.is_editor && selectedArticle.status === "approved" && (
                <form className="inline-form" onSubmit={(event) => { event.preventDefault(); const data = new FormData(event.currentTarget); articleAction("schedule", { scheduled_for: new Date(data.get("scheduled_for")).toISOString() }); }}>
                  <input aria-label="Schedule publish time" name="scheduled_for" type="datetime-local" required />
                  <button className="secondary" disabled={busy}>Schedule</button>
                </form>
              )}
              {user.is_editor && ["approved", "scheduled"].includes(selectedArticle.status) && statusAction("publish", "Publish now")}
              {user.is_editor && ["scheduled", "published"].includes(selectedArticle.status) && statusAction("unpublish", "Unpublish")}
            </div>
            <section className="comments">
              <h2>Editorial comments</h2>
              {comments.map((comment) => <div className="comment" key={comment.id}><strong>{comment.author.full_name}</strong><span className="meta">{new Date(comment.created_at).toLocaleString()}</span><p>{comment.body}</p></div>)}
              <form onSubmit={addComment}>
                <label>Add a comment<textarea name="body" rows="3" required /></label>
                <button className="secondary" disabled={busy}>Comment</button>
              </form>
            </section>
          </article>
        )}

        {page === "sections" && (
          <>
            <header className="page-heading"><div><p className="eyebrow">Newsroom structure</p><h1>Sections</h1></div></header>
            <div className="grid">
              <article className="panel"><h2>Active sections</h2>
                {sections.map((section) => <div className="row section-row" key={section.id}><div><strong>{section.name}</strong><p className="meta">{section.description || "No description"}</p><p className="meta">Editor: {section.owning_editor.full_name}</p></div><span>{section.assigned_writers.length} writers</span></div>)}
                {!sections.length && <p className="muted">No active sections.</p>}
              </article>
              {user.is_editor && <article className="panel"><h2>Create a section</h2><form onSubmit={createSection}>
                <label>Name<input name="name" maxLength="120" required /></label><label>Description<textarea name="description" rows="3" /></label>
                <label>Owning editor<select name="owning_editor_id" required defaultValue=""><option value="" disabled>Select an editor</option>{team.users.filter((item) => item.is_editor).map((editor) => <option value={editor.id} key={editor.id}>{editor.full_name}</option>)}</select></label>
                <button type="button" className="text-button" onClick={showTeam}>Load editors</button>
                <button className="primary compact" disabled={busy}>Create section</button>
              </form></article>}
            </div>
          </>
        )}

        {page === "inbox" && (
          <>
            <header className="page-heading"><div><p className="eyebrow">Updates</p><h1>Inbox</h1></div><button className="secondary" onClick={loadNotifications}>Refresh</button></header>
            <article className="panel">
              {notifications.map((notification) => <div className={`row notification ${notification.read_at ? "" : "unread"}`} key={notification.id}>
                <div><strong>{notification.message}</strong><p className="meta">{new Date(notification.created_at).toLocaleString()}{notification.read_at ? "" : " · Unread"}</p></div>
                {!notification.read_at && <button className="secondary" onClick={() => markNotificationRead(notification)} disabled={busy}>Mark read</button>}
              </div>)}
              {!notifications.length && <p className="muted">You have no notifications.</p>}
            </article>
          </>
        )}

        {page === "team" && user.is_editor && (
          <>
            <header className="page-heading"><div><p className="eyebrow">People</p><h1>Team directory</h1></div></header>
            <div className="grid">
              <article className="panel"><h2>Members</h2>{team.users.map((member) => <div className="row" key={member.id}><div><strong>{member.full_name}</strong><p className="meta">{member.email} · {member.role}</p></div>{member.is_writer && <button className="secondary" onClick={() => requestPromotion(member.id)} disabled={busy}>Request editor promotion</button>}</div>)}</article>
              <article className="panel"><h2>Pending promotions</h2>{team.promotions.map((promotion) => <div className="row" key={promotion.id}><div><strong>{promotion.writer.full_name}</strong><p className="meta">{promotion.approval_count} of 2 approvals</p></div><button className="secondary" onClick={() => approvePromotion(promotion.id)} disabled={busy}>Approve</button></div>)}{!team.promotions.length && <p className="muted">No pending promotion requests.</p>}</article>
            </div>
          </>
        )}
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
