(() => {
  "use strict";
  const $ = (s) => document.querySelector(s),
    escText = (el, x) => (el.textContent = x ?? ""),
    idRef = {};
  let cases = [],
    selected = null,
    revision = 0,
    runId = null,
    approved = false,
    toastTimer;
  const notice = (m) => {
      let t = $("#toast");
      t.textContent = m;
      t.classList.add("show");
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => t.classList.remove("show"), 2600);
    },
    setStatus = (s) => escText($("#caseStatus"), s);
  function clearResult() {
    revision++;
    runId = null;
    approved = false;
    $("#finding").hidden = true;
    $("#copy").disabled = true;
    $("#draftArea").hidden = true;
    $("#approve").disabled = true;
    $("#approve").querySelector("span").textContent = "Approve this draft";
  }
  function renderCases() {
    const box = $("#caseList");
    box.replaceChildren();
    escText($("#caseCount"), String(cases.length).padStart(2, "0"));
    if (!cases.length) {
      box.textContent = "No inbound cases today.";
      return;
    }
    for (const c of cases) {
      let b = document.createElement("button");
      b.type = "button";
      b.className = "case-button" + (selected?.id === c.id ? " active" : "");
      b.setAttribute("aria-pressed", selected?.id === c.id ? "true" : "false");
      let code = document.createElement("span");
      code.className = "case-code";
      code.textContent = c.order?.reference || "";
      let name = document.createElement("span");
      name.className = "case-name";
      name.textContent = c.title || c.order?.product || "Inbound case";
      let meta = document.createElement("span");
      meta.className = "case-meta";
      meta.textContent =
        (c.order?.product || "Paper stock") +
        " · " +
        (c.receiving?.counted ?? "—") +
        " cartons counted";
      b.append(code, name, meta);
      b.addEventListener("click", () => select(c));
      box.append(b);
    }
  }
  function select(c) {
    selected = c;
    clearResult();
    $("#docs").hidden = false;
    $("#emptyState").hidden = true;
    $("#inspection").hidden = false;
    $("#finding").hidden = true;
    $("#caseTitle").textContent = c.title || c.order?.product || "Inbound case";
    $("#caseKicker").textContent = "RECEIVING REVIEW · " + (c.id || "LOCAL");
    $("#orderRef").textContent = c.order?.reference || "—";
    $("#orderProduct").textContent = c.order?.product || "Paper stock";
    $("#orderQty").textContent = c.order?.ordered ?? "—";
    $("#perBox").textContent = c.order?.per_box ?? "—";
    $("#docketRef").textContent = c.docket?.reference || "—";
    $("#docketQty").textContent = c.docket?.boxes ?? "—";
    $("#counted").value = c.receiving?.counted ?? "";
    $("#notes").value = c.receiving?.notes ?? "";
    setStatus("READY");
    paintArt();
    renderCases();
  }
  function paintArt() {
    const count = Math.max(0, Math.floor(Number($("#counted").value) || 0));
    $("#artCount").textContent = count + " CTN";
    const group = $("#cartonStack");
    group.replaceChildren();
    for (let i = 0; i < Math.min(20, count); i++) {
      const [a, b] = [
        [0, 0],
        [1, 0],
        [0, 1],
        [2, 0],
        [1, 1],
        [2, 1],
      ][i % 6];
      const box = document.createElementNS("http://www.w3.org/2000/svg", "use");
      box.setAttribute("href", "#carton");
      box.setAttribute("x", 172 + 47 * (a - b));
      box.setAttribute("y", 102 + 21 * (a + b) - 21 * (1 + Math.floor(i / 6)));
      group.append(box);
    }
  }
  async function loadCases() {
    try {
      let r = await fetch("/cases", { headers: { Accept: "application/json" }, cache: "no-store" });
      let d = await r.json();
      if (!r.ok) throw Error(d.error || "Could not read the local docket.");
      cases = Array.isArray(d.cases) ? d.cases : [];
      renderCases();
      if (cases.length) select(cases[0]);
      else setStatus("NO CASES");
    } catch (e) {
      $("#caseList").textContent = e.message || "Local intake is unavailable.";
      setStatus("OFFLINE");
      notice("Start the local receiving desk to load cases.");
    }
  }
  async function runReview() {
    if (!selected) return;
    let n = $("#counted").valueAsNumber;
    if (!Number.isInteger(n) || n < 0) {
      $("#counted").focus();
      notice("Enter a whole number of cartons.");
      return;
    }
    clearResult();
    const myRevision = revision,
      caseId = selected.id,
      btn = $("#run"),
      data = { id: caseId, counted: n, notes: $("#notes").value };
    btn.disabled = true;
    btn.querySelector("span").textContent = "Checking the paperwork…";
    setStatus("REVIEWING");
    $("#finding").hidden = true;
    try {
      let r = await fetch("/run", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(data),
      });
      let out = await r.json();
      if (!r.ok) throw Error(out.error || "The local review could not finish.");
      if (myRevision !== revision || selected?.id !== caseId) return;
      renderFinding(out);
    } catch (e) {
      if (myRevision === revision) {
        setStatus("ERROR");
        notice(e.message || "Review failed.");
      }
    } finally {
      btn.disabled = false;
      btn.querySelector("span").textContent = "Review this delivery";
    }
  }
  function renderFinding(o) {
    runId = o.run_id || null;
    approved = false;
    setStatus(o.disposition || "REVIEW");
    $("#finding").hidden = false;
    $("#findingTitle").textContent = o.headline || "Check needs review";
    $("#findingReason").textContent = o.reason || "";
    let follow = $("#findingFollowup");
    follow.hidden = !o.followup;
    follow.textContent = o.followup || "";
    let action = $("#findingAction");
    action.hidden = !o.action;
    action.textContent = o.action || "";
    let badge = $("#findingBadge");
    badge.textContent = o.disposition || "REVIEW";
    badge.classList.toggle("alert", ["SHORT", "DAMAGE", "BOTH", "REVIEW"].includes(o.disposition));
    let cit = $("#citations");
    cit.replaceChildren();
    for (const c of o.citations || []) {
      let item = document.createElement("div"),
        label = document.createElement("b"),
        detail = document.createElement("span");
      item.className = "citation";
      label.textContent = c.source || "Source";
      detail.textContent = c.detail || "";
      item.append(label, detail);
      cit.append(item);
    }
    let steps = $("#steps");
    steps.replaceChildren();
    for (const s of o.steps || []) {
      let li = document.createElement("li"),
        tool = document.createElement("span"),
        timing = document.createElement("b");
      tool.textContent = (s.tool ? s.tool + " · " : "") + (s.summary || "Check completed");
      timing.textContent = Number.isFinite(s.duration_ms) ? s.duration_ms + " ms" : "";
      li.append(tool, timing);
      steps.append(li);
    }
    $("#stepCount").textContent = (o.steps || []).length + " checks";
    let area = $("#draftArea");
    area.hidden = !o.draft;
    $("#draftText").textContent = o.draft || "";
    $("#approve").disabled = !runId;
    $("#copy").disabled = true;
    $("#draftCaption").textContent = "Review before approval. Nothing is sent from this desk.";
    $("#finding").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  async function approve() {
    if (!runId || approved) return;
    let rev = revision,
      btn = $("#approve");
    btn.disabled = true;
    try {
      let r = await fetch("/approve", {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({ run_id: runId }),
        }),
        d = await r.json();
      if (!r.ok) throw Error(d.error || "Approval failed.");
      if (rev !== revision) return;
      approved = true;
      if (typeof d.draft === "string") $("#draftText").textContent = d.draft;
      $("#copy").disabled = false;
      btn.querySelector("span").textContent = "Draft approved";
      $("#draftCaption").textContent = "Approved locally. No message has been sent.";
      notice("Draft approved on this computer.");
    } catch (e) {
      if (rev === revision) notice(e.message || "Approval failed.");
    } finally {
      if (rev === revision) btn.disabled = approved;
    }
  }
  async function copyNote() {
    if (!approved) return;
    try {
      await navigator.clipboard.writeText($("#draftText").textContent);
      notice("Approved draft copied.");
    } catch {
      notice("Clipboard is unavailable. Select the draft to copy it.");
    }
  }
  $("#run").addEventListener("click", runReview);
  $("#approve").addEventListener("click", approve);
  $("#copy").addEventListener("click", copyNote);
  for (const e of [$("#counted"), $("#notes")])
    e.addEventListener("input", () => {
      paintArt();
      clearResult();
      setStatus("EDITED");
    });
  $("#minus").addEventListener("click", () => {
    $("#counted").value = Math.max(0, (Number($("#counted").value) || 0) - 1);
    $("#counted").dispatchEvent(new Event("input", { bubbles: true }));
  });
  $("#plus").addEventListener("click", () => {
    $("#counted").value = (Number($("#counted").value) || 0) + 1;
    $("#counted").dispatchEvent(new Event("input", { bubbles: true }));
  });
  loadCases();
})();
