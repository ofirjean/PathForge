// Tiny fetch wrapper that injects the JWT and handles errors uniformly.
window.PathForge = window.PathForge || {};

(function (PF) {
  const TOKEN_KEY = "pathforge_token";
  const USER_KEY = "pathforge_user";

  PF.token = {
    get: () => localStorage.getItem(TOKEN_KEY),
    set: (t) => localStorage.setItem(TOKEN_KEY, t),
    clear: () => {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
    },
  };

  PF.user = {
    get: () => {
      const raw = localStorage.getItem(USER_KEY);
      try {
        return raw ? JSON.parse(raw) : null;
      } catch (_e) {
        return null;
      }
    },
    set: (u) => localStorage.setItem(USER_KEY, JSON.stringify(u)),
  };

  PF.toast = function (message, kind = "") {
    const el = document.getElementById("toast");
    if (!el) return;
    el.textContent = message;
    el.className = "toast" + (kind ? " " + kind : "");
    el.hidden = false;
    clearTimeout(PF._toastTimer);
    PF._toastTimer = setTimeout(() => {
      el.hidden = true;
    }, 3500);
  };

  async function request(method, path, body) {
    const headers = { "Content-Type": "application/json" };
    const t = PF.token.get();
    if (t) headers["Authorization"] = "Bearer " + t;

    let response;
    try {
      response = await fetch(path, {
        method,
        headers,
        body: body !== undefined ? JSON.stringify(body) : undefined,
      });
    } catch (err) {
      throw new Error("Network error: " + err.message);
    }

    let data = null;
    const text = await response.text();
    if (text) {
      try {
        data = JSON.parse(text);
      } catch (_e) {
        data = { raw: text };
      }
    }

    if (response.status === 401) {
      // Drop credentials and bounce to login (unless we already are).
      PF.token.clear();
      if (!/^\/(register)?$/.test(window.location.pathname)) {
        window.location.href = "/";
      }
    }

    if (!response.ok) {
      const msg = (data && data.error) || `Request failed (${response.status})`;
      const error = new Error(msg);
      error.status = response.status;
      error.data = data;
      throw error;
    }
    return data;
  }

  PF.api = {
    get: (path) => request("GET", path),
    post: (path, body) => request("POST", path, body || {}),
    put: (path, body) => request("PUT", path, body || {}),
    del: (path) => request("DELETE", path),
  };
})(window.PathForge);
