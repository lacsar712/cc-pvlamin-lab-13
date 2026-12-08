window.PV = {
  tokenKey: "pvlamin_token",
  getToken() { try { return sessionStorage.getItem(this.tokenKey) || ""; } catch (_) { return ""; } },
  setToken(token) {
    try {
      if (token) sessionStorage.setItem(this.tokenKey, token);
      else sessionStorage.removeItem(this.tokenKey);
    } catch (_) {}
  },
  headers(extra) {
    const h = Object.assign({}, extra || {});
    const token = this.getToken();
    if (token) h["X-Pvlamin-Token"] = token;
    return h;
  },
  wireChrome() {
    const btn = document.getElementById("btn-logout");
    if (btn && !btn.dataset.bound) {
      btn.dataset.bound = "1";
      btn.onclick = async () => {
        try { await this.post("/api/logout", {}); } catch (_) {}
        this.setToken("");
        location.href = "/login";
      };
    }
  },
  async boot(title) {
    this.wireChrome();
    let me = null;
    try { me = await this.get("/api/me"); } catch (_) { me = null; }
    if (!me || !me.user) { location.href = "/login"; return; }
    const banner = document.getElementById("session-banner");
    if (banner) banner.textContent = me.user.username + " · " + me.user.role + (title ? " · " + title : "");
    if (me.user.role !== "dispatcher") {
      document.querySelectorAll("[data-write-only]").forEach((el) => {
        el.style.opacity = .5;
        el.querySelectorAll("input,button,select").forEach(i => i.disabled = true);
      });
    }
    this.renderChainHint();
  },
  renderChainHint() {
    const box = document.getElementById("triage-hint");
    if (!box) return;
    this.get("/api/gate/triage").then((data) => {
      if (!data.items || !data.items.length) {
        box.innerHTML = '<span class="chip ok">当前无阻断提示</span>';
        return;
      }
      box.innerHTML = `<p class="muted">共 ${data.count} 条</p><ul>` +
        data.items.slice(0, 12).map(i => `<li><span class="chip warn">${i.kind}</span> ${i.ref} · ${i.text}</li>`).join("") +
        "</ul>";
    }).catch((e) => { box.textContent = e.message || String(e); });
  },
  renderReadiness(el, readiness) {
    if (!el || !readiness) return;
    el.innerHTML = `<p>${readiness.summary_zh || ""}</p>` + (readiness.checks || []).map(c =>
      `<div class="chip ${c.ok ? "ok" : "warn"}">${c.title}: ${c.ok ? "可继续" : "阻断"}</div> <span class="muted">${c.detail}</span><br/>`
    ).join("");
  },
  async get(url) {
    const r = await fetch(url, { credentials: "same-origin", headers: this.headers() });
    if (r.status === 401) { this.setToken(""); location.href = "/login"; throw new Error("未登录"); }
    return r.json();
  },
  async post(url, body) {
    const r = await fetch(url, {
      method: "POST", credentials: "same-origin",
      headers: this.headers({ "Content-Type": "application/json" }),
      body: JSON.stringify(body || {})
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error || ("HTTP " + r.status));
    return data;
  },
  async api(method, url, body) {
    if (method === "GET") return this.get(url);
    const data = await this.post(url, body);
    if (data.token) this.setToken(data.token);
    return data;
  },
  renderTable(el, rows, prefer) {
    if (!el) return;
    if (!rows || !rows.length) { el.innerHTML = "<p class=\"muted\">暂无数据</p>"; return; }
    const keys = prefer && prefer.length ? [...new Set([...prefer, ...Object.keys(rows[0])])] : Object.keys(rows[0]);
    el.innerHTML = "<table><thead><tr>" + keys.map(k => `<th>${k}</th>`).join("") + "</tr></thead><tbody>" +
      rows.map(r => "<tr>" + keys.map(k => `<td>${r[k] ?? ""}</td>`).join("") + "</tr>").join("") + "</tbody></table>";
  },
  flash(msg, err) {
    const bar = document.getElementById("flash-bar");
    if (!bar) { alert(msg); return; }
    bar.classList.remove("hidden");
    bar.classList.toggle("err", !!err);
    bar.textContent = String(msg && msg.message ? msg.message : msg);
  },
  /* ---------------- pv13 离厂封存 / 教练门闩面板 ---------------- */
  async gatePanel(rootId) {
    const root = document.getElementById(rootId);
    if (!root) return;
    const q = (sel) => root.querySelector(sel);
    const render = async () => {
      const ref = (q("#gate-ref") || {}).value || "";
      const [seals, snap] = await Promise.all([
        this.get("/api/gate/seals").catch(() => ({ items: [] })),
        this.get("/api/gate/snapshot?ref=" + encodeURIComponent(ref)).catch(() => ({})),
      ]);
      const items = seals.items || [];
      q("#gate-seals").innerHTML = items.length
        ? items.map(s => `<tr><td>${s.pallet_no}</td><td>${s.batch_no}</td><td><span class="chip warn">已封·教练灯灭</span></td><td class="muted">${s.seal_stamp}</td></tr>`).join("")
        : '<tr><td colspan="4" class="muted">暂无离厂封存</td></tr>';
      const lamps = (snap && snap.coach_lamps) || {};
      const lit = Object.entries(lamps).filter(([, v]) => v).length;
      q("#gate-coach").innerHTML = lit
        ? Object.entries(lamps).filter(([, v]) => v).map(([b]) => `<span class="chip warn">${b} 教练灯亮</span>`).join("")
        : '<span class="chip ok">无离厂批教练灯亮（离厂后教练灯不得亮）</span>';
      q("#gate-pump").innerHTML = items.length
        ? items.map(s => `<span class="chip warn">${s.batch_no} 泵段复审红·真空段冻结</span>`).join(" ")
        : '<span class="chip ok">无离厂批，泵段复审无假绿</span>';
    };
    root.querySelectorAll("[data-gate-action]").forEach(btn => {
      btn.onclick = async () => {
        try {
          if (btn.dataset.gateAction === "depart") {
            await this.post("/api/gate/depart", {
              pallet_no: q("#gate-pallet").value.trim(),
              batch_no: q("#gate-batch").value.trim(),
              reason: q("#gate-reason").value.trim() || "托盘离场封存",
            });
            this.flash("已离厂封存（三件套同戳，离厂戳不揭）", false);
          } else if (btn.dataset.gateAction === "shadow") {
            await this.post("/api/gate/coach-shadow", {
              pallet_no: q("#gate-pallet").value.trim(),
              batch_no: q("#gate-batch").value.trim(),
              status: q("#gate-status").value.trim() || "试压",
              intent: q("#gate-reason").value.trim(),
            });
            this.flash("教练意图已入旁路只读历史层，主档零改", false);
          } else if (btn.dataset.gateAction === "release") {
            const b = q("#gate-batch").value.trim();
            const d = await this.get("/api/gate/release?batch_no=" + encodeURIComponent(b));
            this.flash(d.releasable ? "闸口放行" : ("闸口拦截：" + (d.reason || "不可放行")), !d.releasable);
          } else if (btn.dataset.gateAction === "pump") {
            const b = q("#gate-batch").value.trim();
            const d = await this.get("/api/gate/pump-review?batch_no=" + encodeURIComponent(b));
            this.flash((d.green ? "泵段复审绿灯" : "泵段复审红灯") + (d.reason ? "：" + d.reason : ""), !d.green);
          }
          await render();
        } catch (e) { this.flash(e, true); }
      };
    });
    q("#gate-refresh").onclick = () => render().catch(e => this.flash(e, true));
    await render();
  }
};
PV.wireChrome();
