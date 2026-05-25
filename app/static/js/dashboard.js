(function (PF) {
  function fmtDate(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    return d.toLocaleDateString(undefined, {
      year: "numeric",
      month: "short",
      day: "numeric",
    });
  }

  function renderCards(roadmaps) {
    const grid = document.getElementById("roadmaps-grid");
    const empty = document.getElementById("empty-state");
    grid.innerHTML = "";
    if (!roadmaps.length) {
      empty.hidden = false;
      return;
    }
    empty.hidden = true;

    for (const r of roadmaps) {
      const a = document.createElement("a");
      a.href = `/roadmap/${r.id}`;
      a.className = "roadmap-card";
      a.innerHTML = `
        <h3></h3>
        <div class="progress-bar"><span style="width:${r.percent}%"></span></div>
        <div class="card-meta">
          <span>${r.completed_count}/${r.topic_count} topics · ${r.percent}%</span>
          <span>${fmtDate(r.created_at)}</span>
        </div>`;
      a.querySelector("h3").textContent = r.topic_name;
      grid.appendChild(a);
    }
  }

  async function load() {
    try {
      const data = await PF.api.get("/api/roadmaps");
      renderCards(data.roadmaps || []);
    } catch (err) {
      PF.toast(err.message, "error");
    }
  }

  function wireDialog() {
    const dialog = document.getElementById("new-roadmap-dialog");
    const openBtn = document.getElementById("new-roadmap-btn");
    const cancelBtn = document.getElementById("cancel-new-roadmap");
    const form = document.getElementById("new-roadmap-form");
    const errEl = document.getElementById("new-roadmap-error");
    const submitBtn = document.getElementById("generate-btn");

    openBtn.addEventListener("click", () => {
      errEl.hidden = true;
      form.reset();
      dialog.showModal();
    });
    cancelBtn.addEventListener("click", () => dialog.close());

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      errEl.hidden = true;
      const fd = new FormData(form);
      const topic = (fd.get("topic") || "").toString().trim();
      if (!topic) return;

      submitBtn.disabled = true;
      submitBtn.textContent = "Generating...";
      try {
        const data = await PF.api.post("/api/roadmaps", { topic });
        dialog.close();
        if (data.roadmap && data.roadmap.id) {
          window.location.href = `/roadmap/${data.roadmap.id}`;
        } else {
          load();
        }
      } catch (err) {
        errEl.textContent = err.message;
        errEl.hidden = false;
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = "Generate";
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    const u = PF.user.get();
    const w = document.getElementById("welcome");
    if (w && u) w.textContent = `Signed in as ${u.username}`;
    wireDialog();
    load();
  });
})(window.PathForge);
