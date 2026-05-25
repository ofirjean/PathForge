(function (PF) {
  document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("login-form");
    const errEl = document.getElementById("login-error");
    if (!form) return;

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      errEl.hidden = true;
      const btn = form.querySelector("button[type=submit]");
      btn.disabled = true;
      const fd = new FormData(form);
      try {
        const data = await PF.api.post("/api/auth/login", {
          username: fd.get("identifier"),
          password: fd.get("password"),
        });
        PF.token.set(data.token);
        PF.user.set(data.user);
        window.location.href = "/dashboard";
      } catch (err) {
        errEl.textContent = err.message;
        errEl.hidden = false;
      } finally {
        btn.disabled = false;
      }
    });
  });
})(window.PathForge);
