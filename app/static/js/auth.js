// Auth gating + nav handling for every page.
(function (PF) {
  const PUBLIC_PATHS = ["/", "/register"];

  function isPublic() {
    return PUBLIC_PATHS.includes(window.location.pathname);
  }

  function gateRoute() {
    const token = PF.token.get();
    if (!token && !isPublic()) {
      window.location.replace("/");
      return;
    }
    if (token && isPublic()) {
      window.location.replace("/dashboard");
    }
  }

  function wireNav() {
    const nav = document.getElementById("main-nav");
    if (!nav) return;
    if (isPublic()) {
      nav.style.display = "none";
      return;
    }
    const logout = document.getElementById("logout-link");
    if (logout) {
      logout.addEventListener("click", (e) => {
        e.preventDefault();
        PF.token.clear();
        window.location.href = "/";
      });
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    gateRoute();
    wireNav();
  });
})(window.PathForge);
