(function (PF) {
  document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("register-form");
    const errEl = document.getElementById("register-error");
    if (!form) return;

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      errEl.hidden = true;
      const btn = form.querySelector("button[type=submit]");
      btn.disabled = true;
      const fd = new FormData(form);
      try {
        const data = await PF.api.post("/api/auth/register", {
          username: fd.get("username"),
          email: fd.get("email"),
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
