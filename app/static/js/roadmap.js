// Roadmap view: D3 node graph + chatbot refinement.
(function (PF) {
  const state = {
    roadmapId: null,
    roadmap: null,
    activeLevel: "beginner",
  };

  // ---------- API + state ----------
  async function loadRoadmap() {
    const data = await PF.api.get(`/api/roadmaps/${state.roadmapId}`);
    state.roadmap = data.roadmap;
    document.getElementById("roadmap-title").textContent =
      state.roadmap.topic_name;
    const sub = document.getElementById("roadmap-subtitle");
    const p = state.roadmap.progress;
    sub.textContent = `${p.completed}/${p.total} topics completed (${p.percent}%)`;
    renderLevel();
  }

  async function toggleTopic(topicId) {
    try {
      const data = await PF.api.post(
        `/api/roadmaps/topics/${topicId}/complete`,
      );
      // Mutate locally without a full refetch.
      for (const lvl of Object.keys(state.roadmap.levels)) {
        for (const t of state.roadmap.levels[lvl]) {
          if (t.id === topicId) t.completed = data.completed;
        }
      }
      recomputeProgress();
      renderLevel();
    } catch (err) {
      PF.toast(err.message, "error");
    }
  }

  function recomputeProgress() {
    let total = 0;
    let completed = 0;
    for (const lvl of Object.keys(state.roadmap.levels)) {
      for (const t of state.roadmap.levels[lvl]) {
        total += 1;
        if (t.completed) completed += 1;
      }
    }
    state.roadmap.progress = {
      total,
      completed,
      percent: total ? Math.round((completed / total) * 1000) / 10 : 0,
    };
    const sub = document.getElementById("roadmap-subtitle");
    sub.textContent = `${completed}/${total} topics completed (${state.roadmap.progress.percent}%)`;
  }

  // ---------- Level tabs ----------
  function wireLevelTabs() {
    const tabs = document.getElementById("level-tabs");
    tabs.addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-level]");
      if (!btn) return;
      state.activeLevel = btn.dataset.level;
      tabs
        .querySelectorAll("button")
        .forEach((b) => b.classList.toggle("active", b === btn));
      renderLevel();
    });
  }

  // ---------- D3 rendering ----------
  function renderLevel() {
    const topics = (state.roadmap.levels[state.activeLevel] || [])
      .slice()
      .sort((a, b) => a.order_index - b.order_index);

    const svg = d3.select("#graph");
    svg.selectAll("*").remove();

    if (!topics.length) {
      svg
        .append("text")
        .attr("x", "50%")
        .attr("y", "50%")
        .attr("text-anchor", "middle")
        .attr("fill", "#94a3b8")
        .text("No topics in this level yet - try the chatbot!");
      return;
    }

    // Use the SVG's actual rendered size for layout.
    const node = svg.node();
    const rect = node.getBoundingClientRect();
    const width = Math.max(360, rect.width);
    const height = Math.max(420, rect.height);
    svg.attr("viewBox", `0 0 ${width} ${height}`);

    // Build a simple zig-zag layout: 3 columns (or fewer if few topics),
    // wrapping to a new row each time we run out of width.
    const cols = Math.min(3, Math.max(1, Math.floor(width / 220)));
    const rowGap = 140;
    const colGap = (width - 80) / Math.max(cols - 1, 1);

    const positioned = topics.map((t, i) => {
      const row = Math.floor(i / cols);
      const inRow = i % cols;
      // Reverse direction every other row for a snake / zig-zag flow.
      const x =
        row % 2 === 0
          ? 40 + inRow * colGap
          : 40 + (cols - 1 - inRow) * colGap;
      const y = 60 + row * rowGap;
      return { ...t, x, y };
    });

    const links = positioned
      .slice(0, -1)
      .map((src, i) => ({ source: src, target: positioned[i + 1] }));

    // Arrow marker
    svg
      .append("defs")
      .append("marker")
      .attr("id", "arrow")
      .attr("viewBox", "0 -5 10 10")
      .attr("refX", 24)
      .attr("refY", 0)
      .attr("markerWidth", 8)
      .attr("markerHeight", 8)
      .attr("orient", "auto")
      .append("path")
      .attr("d", "M0,-5L10,0L0,5")
      .attr("fill", "#64748b");

    svg
      .append("g")
      .selectAll("path.link")
      .data(links)
      .enter()
      .append("path")
      .attr("class", "link")
      .attr("d", (d) => curvePath(d.source, d.target));

    const g = svg
      .append("g")
      .selectAll("g.node")
      .data(positioned, (d) => d.id)
      .enter()
      .append("g")
      .attr("class", "node")
      .attr("transform", (d) => `translate(${d.x}, ${d.y})`)
      .on("click", (_evt, d) => toggleTopic(d.id));

    g.append("circle")
      .attr("r", 28)
      .attr("class", (d) => (d.completed ? "done" : "todo"));

    g.append("title").text((d) => `${d.title}\n\n${d.description || ""}`);

    g.append("text")
      .attr("dy", 5)
      .text((d, i) => i + 1);

    g.append("text")
      .attr("dy", 50)
      .text((d) => truncate(d.title, 28))
      .attr("class", "label");
  }

  function curvePath(a, b) {
    const mx = (a.x + b.x) / 2;
    const my = (a.y + b.y) / 2;
    return `M${a.x},${a.y} Q${mx},${my} ${b.x},${b.y}`;
  }

  function truncate(s, n) {
    if (!s) return "";
    return s.length > n ? s.slice(0, n - 1) + "…" : s;
  }

  // ---------- Chat ----------
  function appendMessage(text, kind) {
    const log = document.getElementById("chat-log");
    const el = document.createElement("div");
    el.className = "chat-msg " + kind;
    el.textContent = text;
    log.appendChild(el);
    log.scrollTop = log.scrollHeight;
  }

  function wireChat() {
    const form = document.getElementById("chat-form");
    const input = document.getElementById("chat-input");
    appendMessage(
      "Hi! Tell me to add a topic to a level, or to remove a topic.",
      "bot",
    );

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const message = input.value.trim();
      if (!message) return;
      appendMessage(message, "user");
      input.value = "";
      input.disabled = true;

      try {
        const data = await PF.api.post(
          `/api/roadmaps/${state.roadmapId}/chat`,
          { message },
        );
        appendMessage(data.reply || "(no reply)", "bot");
        if (data.roadmap) {
          state.roadmap = data.roadmap;
          recomputeProgress();
          renderLevel();
        }
      } catch (err) {
        appendMessage("Error: " + err.message, "error");
      } finally {
        input.disabled = false;
        input.focus();
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    const root = document.querySelector(".roadmap-view");
    state.roadmapId = parseInt(root.dataset.roadmapId, 10);
    wireLevelTabs();
    wireChat();
    loadRoadmap().catch((err) => PF.toast(err.message, "error"));
    window.addEventListener("resize", () => {
      if (state.roadmap) renderLevel();
    });
  });
})(window.PathForge);
