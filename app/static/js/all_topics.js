(function (PF) {
  let topics = [];

  function render(filter = "") {
    const tbody = document.getElementById("topics-body");
    const empty = document.getElementById("empty");
    tbody.innerHTML = "";
    const q = filter.trim().toLowerCase();
    const rows = topics.filter((t) => {
      if (!q) return true;
      return (
        t.title.toLowerCase().includes(q) ||
        (t.description || "").toLowerCase().includes(q) ||
        t.roadmap_topic_name.toLowerCase().includes(q) ||
        t.level.toLowerCase().includes(q)
      );
    });
    if (!rows.length) {
      empty.hidden = false;
      return;
    }
    empty.hidden = true;
    for (const t of rows) {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>
          <input type="checkbox" class="completion-checkbox" data-id="${t.id}" ${
            t.completed ? "checked" : ""
          } />
        </td>
        <td class="title-cell"></td>
        <td><span class="level-pill ${t.level}">${t.level}</span></td>
        <td class="roadmap-cell"></td>
        <td class="desc-cell"></td>`;
      tr.querySelector(".title-cell").textContent = t.title;
      const link = document.createElement("a");
      link.href = `/roadmap/${t.roadmap_id}`;
      link.textContent = t.roadmap_topic_name;
      tr.querySelector(".roadmap-cell").appendChild(link);
      tr.querySelector(".desc-cell").textContent = t.description || "";
      tbody.appendChild(tr);
    }

    tbody.querySelectorAll(".completion-checkbox").forEach((cb) => {
      cb.addEventListener("change", async (e) => {
        const id = parseInt(e.target.dataset.id, 10);
        try {
          const data = await PF.api.post(
            `/api/roadmaps/topics/${id}/complete`,
            { completed: e.target.checked },
          );
          const t = topics.find((x) => x.id === id);
          if (t) t.completed = data.completed;
        } catch (err) {
          e.target.checked = !e.target.checked;
          PF.toast(err.message, "error");
        }
      });
    });
  }

  async function load() {
    try {
      const data = await PF.api.get("/api/roadmaps/topics/all");
      topics = data.topics || [];
      render();
    } catch (err) {
      PF.toast(err.message, "error");
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    const filter = document.getElementById("topic-filter");
    filter.addEventListener("input", (e) => render(e.target.value));
    load();
  });
})(window.PathForge);
