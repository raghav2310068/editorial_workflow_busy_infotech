import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

async function api(path, options = {}) {
  const unsafe = !["GET", "HEAD", "OPTIONS"].includes((options.method || "GET").toUpperCase());
  const csrfToken = document.cookie
    .split("; ")
    .find((item) => item.startsWith("csrftoken="))
    ?.split("=")[1];
  const response = await fetch(path, {
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(unsafe && csrfToken ? { "X-CSRFToken": csrfToken } : {}),
      ...(options.headers || {}),
    },
    ...options,
  });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      detail = (await response.json()).detail || detail;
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
  const [error, setError] = useState("");
  const [mode, setMode] = useState("login");

  async function refresh() {
    const me = await api("/api/auth/me/");
    setUser(me);
    setArticles(await api("/api/articles/"));
    setSections(await api("/api/sections/"));
  }

  useEffect(() => {
    api("/api/auth/me/")
      .then(async (me) => {
        setUser(me);
        setArticles(await api("/api/articles/"));
        setSections(await api("/api/sections/"));
      })
      .catch(() => setUser(null));
  }, []);

  async function submitAuth(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setError("");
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
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  }

  async function logout() {
    await api("/api/auth/logout/", { method: "POST", body: "{}" });
    setUser(null);
  }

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
            <label>Email<input name="email" type="email" required /></label>
            <label>Password<input name="password" type="password" required /></label>
            {mode === "signup" && <label>Confirm password<input name="password_confirm" type="password" required /></label>}
            {error && <p className="error">{error}</p>}
            <button className="primary" type="submit">{mode === "login" ? "Sign in" : "Create writer account"}</button>
          </form>
        </section>
      </main>
    );
  }

  return (
    <main className="shell">
      <nav>
        <strong>Editorial Workflow</strong>
        <div>
          <span>{user.full_name} · {user.role}</span>
          <button onClick={logout}>Sign out</button>
        </div>
      </nav>
      <section className="content">
        <header>
          <div>
            <p className="eyebrow">Workspace</p>
            <h1>Newsroom overview</h1>
          </div>
        </header>
        <div className="grid">
          <article className="panel">
            <h2>Sections</h2>
            {sections.length ? sections.map((section) => (
              <div className="row" key={section.id}>
                <strong>{section.name}</strong>
                <span>{section.assigned_writers.length} writers</span>
              </div>
            )) : <p className="muted">No active sections.</p>}
          </article>
          <article className="panel">
            <h2>Articles</h2>
            {articles.length ? articles.map((article) => (
              <div className="row" key={article.id}>
                <strong>{article.title}</strong>
                <span className={`status ${article.status}`}>{article.status.replace("_", " ")}</span>
              </div>
            )) : <p className="muted">No visible articles.</p>}
          </article>
        </div>
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
