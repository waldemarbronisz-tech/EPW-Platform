/* EPW OS browser panel (etap 4). Plain JavaScript, no framework, no build
   step, nothing loaded from the internet. Every number comes from the
   REST API behind a login (a session cookie); every command goes through
   POST /api/v1/commands - the same CommandManager path the touchscreen
   and Home Assistant use - with a confirmation and the refusal's reason
   shown as the controller gave it. The panel edits no project structure. */
(function () {
  "use strict";
  var I18N = {};
  var lang = (localStorage.getItem("epw.lang") || (navigator.language || "en").slice(0, 2)) === "pl" ? "pl" : "en";
  var me = null;                 // GET /api/v1/session
  var points = null;             // GET /api/v1/points
  var page = localStorage.getItem("epw.page") || "overview";
  var timer = null;
  var POLL_MS = 2000;

  function t(key, params) {
    var text = (I18N[lang] && I18N[lang][key]) || (I18N.en && I18N.en[key]) || key;
    if (params) { Object.keys(params).forEach(function (k) { text = text.replace("{" + k + "}", params[k]); }); }
    return text;
  }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"})[c]; }); }
  function $(id) { return document.getElementById(id); }
  function applyI18n() {
    document.querySelectorAll("[data-i18n]").forEach(function (el) { el.textContent = t(el.getAttribute("data-i18n")); });
    document.documentElement.lang = lang;
  }
  function api(method, path, body) {
    return fetch(path, {
      method: method, credentials: "same-origin",
      headers: body ? {"Content-Type": "application/json"} : {},
      body: body ? JSON.stringify(body) : undefined
    }).then(function (r) {
      return r.text().then(function (text) {
        var data = null;
        try { data = text ? JSON.parse(text) : null; } catch (e) { data = {detail: text}; }
        return {ok: r.ok, status: r.status, data: data};
      });
    });
  }
  function message(text, cls) {
    var el = $("message");
    el.textContent = text || "";
    el.className = cls || "";
  }
  function fmtValue(tag) {
    if (tag.data_type === "BOOL") { return t(tag.value ? "value.true" : "value.false"); }
    if (typeof tag.value === "number") { return Number.isInteger(tag.value) ? String(tag.value) : tag.value.toFixed(2); }
    return esc(tag.value);
  }
  function quality(q) {
    var cls = q === "GOOD" ? "ok" : (q === "BAD" || q === "COMM_FAILURE" ? "alarm" : "warning");
    return '<span class="' + cls + '">' + esc(t("quality." + q)) + "</span>";
  }
  function lamp(tag) {
    if (tag.quality !== "GOOD" && tag.quality !== "SIMULATED") { return '<span class="lamp bad"></span>'; }
    return '<span class="lamp ' + (tag.value ? "on" : "off") + '"></span>';
  }
  function levelAtLeast(level) {
    var order = ["User", "Operator", "Engineer"];
    return me && order.indexOf(me.level) >= order.indexOf(level);
  }
  function canControl() { return levelAtLeast("Operator") && me.remote_allowed; }
  function pointInfo(address) {
    if (!points) { return {}; }
    for (var i = 0; i < points.points.length; i++) { if (points.points[i].address === address) { return points.points[i]; } }
    return {};
  }
  function kindOf(tagName) { var parts = tagName.split("."); return parts.length === 3 ? parts[1] : null; }

  // --- session -------------------------------------------------------------------------------
  function showLogin(msg) {
    $("app").classList.add("hidden");
    $("login-screen").classList.remove("hidden");
    $("login-message").textContent = msg || "";
    if (timer) { clearInterval(timer); timer = null; }
  }
  function showApp() {
    $("login-screen").classList.add("hidden");
    $("app").classList.remove("hidden");
    $("status-user").textContent = me.name || me.user || me.level;
    $("status-level").textContent = me.level;
    $("nav-accounts").classList.toggle("hidden", !levelAtLeast("Engineer"));
    selectPage(page);
    if (!timer) { timer = setInterval(refresh, POLL_MS); }
  }
  function whoami() {
    return api("GET", "/api/v1/session").then(function (r) {
      if (!r.ok) { me = null; showLogin(); return false; }
      me = r.data;
      return api("GET", "/api/v1/points").then(function (p) { points = p.ok ? p.data : {points: [], apparatuses: [], commands: []}; showApp(); return true; });
    });
  }
  $("login-form").addEventListener("submit", function (ev) {
    ev.preventDefault();
    api("POST", "/api/v1/session", {user: $("login-user").value, password: $("login-password").value}).then(function (r) {
      $("login-password").value = "";
      if (!r.ok) { $("login-message").textContent = t("login.failed"); return; }
      whoami();
    });
  });
  $("logout").addEventListener("click", function () { api("DELETE", "/api/v1/session").then(function () { me = null; showLogin(); }); });
  function toggleLang() { lang = lang === "pl" ? "en" : "pl"; localStorage.setItem("epw.lang", lang); applyI18n(); if (me) { selectPage(page); } }
  $("lang").addEventListener("click", toggleLang);
  $("login-lang").addEventListener("click", toggleLang);

  // --- pages ------------------------------------------------------------------------------------
  document.querySelectorAll("#nav button[data-page]").forEach(function (b) {
    b.addEventListener("click", function () { selectPage(b.getAttribute("data-page")); });
  });
  function selectPage(name) {
    page = name;
    localStorage.setItem("epw.page", name);
    document.querySelectorAll("#nav button[data-page]").forEach(function (b) { b.classList.toggle("active", b.getAttribute("data-page") === name); });
    $("page-header").textContent = t("nav." + name);
    message("");
    refresh();
  }
  function refresh() {
    var render = PAGES[page];
    if (!render) { return; }
    render().then(function (html) {
      $("content").innerHTML = html;
      $("status-offline").classList.add("hidden");
      $("status-time").textContent = new Date().toLocaleTimeString();
      wireButtons();
    }).catch(function (e) {
      if (e && e.status === 401) { showLogin(); return; }
      $("status-offline").classList.remove("hidden");
    });
  }
  function need(r) { if (!r.ok) { throw r; } return r.data; }
  function table(headers, rows) {
    return '<div class="table-wrap"><table><thead><tr>' + headers.map(function (h) { return "<th>" + esc(h) + "</th>"; }).join("") +
      "</tr></thead><tbody>" + rows.join("") + "</tbody></table></div>";
  }
  function kv(pairs) {
    return '<div class="kv">' + pairs.map(function (p) { return '<span class="k">' + esc(p[0]) + "</span><span>" + p[1] + "</span>"; }).join("") + "</div>";
  }

  var PAGES = {
    overview: function () {
      return Promise.all([api("GET", "/api/v1/health"), api("GET", "/api/v1/project"), api("GET", "/api/v1/logic"),
        api("GET", "/api/v1/mode"), api("GET", "/api/v1/control-place"), api("GET", "/api/v1/modules"),
        api("GET", "/api/v1/alarms"), api("GET", "/api/v1/tags?prefix=Cabinet.Core."), api("GET", "/api/v1/session")])
      .then(function (r) {
        var health = need(r[0]), project = need(r[1]), logic = r[2].ok ? r[2].data : null, mode = need(r[3]);
        var place = need(r[4]), modules = need(r[5]), alarms = need(r[6]), board = need(r[7]);
        me = need(r[8]);
        $("status-local").classList.toggle("hidden", me.remote_allowed);
        var subs = Object.keys(health.subsystems).map(function (k) {
          var v = health.subsystems[k]; return [k, '<span class="' + (v === "RUNNING" ? "ok" : "alarm") + '">' + esc(v) + "</span>"]; });
        var logicText = !logic || !logic.loaded ? t("overview.logic.none") :
          '<span class="' + (logic.running ? "ok" : "alarm") + '">' + t(logic.running ? "overview.logic.running" : "overview.logic.stopped") + "</span>" +
          " · " + esc(logic.scan_count) + " " + t("overview.logic.scans") + " · " + t("overview.logic.cycle") + " " + esc(logic.cycle_time_ms) + " ms";
        var buses = modules.buses.length ? modules.buses.map(function (b) {
          var cards = modules.modules.filter(function (m) { return m.bus === b.bus; });
          var online = cards.filter(function (m) { return m.online; }).length;
          var txt = b.unavailable_reason ? '<span class="alarm">' + t("overview.bus.unavailable") + "</span>" :
            '<span class="' + (online === cards.length ? "ok" : "warning") + '">' + online + "/" + cards.length + " " + t("overview.bus.cards") + "</span>";
          return [t("overview.bus") + " " + esc(b.bus) + " (" + esc(b.transport) + " " + esc(b.port || b.host) + ")", txt];
        }) : [[t("overview.buses"), t("overview.none")]];
        var boardPairs = board.length ? board.map(function (tag) {
          var name = tag.name.replace("Cabinet.Core.", "");
          var v = fmtValue(tag);
          if (name === "WatchdogKicking") { v = '<span class="' + (tag.value ? "ok" : "alarm") + '">' + t(tag.value ? "overview.kicking" : "overview.not_kicking") + "</span>"; }
          return [name, v + (tag.quality === "GOOD" ? "" : " " + quality(tag.quality))];
        }) : [[t("overview.board"), t("overview.board.none")]];
        var alarmRows = alarms.length ? alarms.map(function (a) { return '<div class="alarm">' + esc(a.id) + ": " + esc(a.message) + "</div>"; }).join("") : t("overview.none");
        return '<div class="cards">' +
          '<div class="card raised"><h3>' + t("overview.controller") + "</h3>" + kv([
            [t("overview.project"), esc(project.name) + (project.revision != null ? " · " + t("overview.revision") + " " + esc(project.revision) : "")],
            [t("overview.status"), '<span class="' + (health.status === "UP" ? "ok" : "alarm") + '">' + esc(health.status) + "</span>"],
            [t("overview.mode"), esc(mode.mode)], [t("overview.control_place"), esc(place.control_place)],
            [t("overview.logic"), logicText]].concat(subs)) + "</div>" +
          '<div class="card raised"><h3>' + t("overview.buses") + "</h3>" + kv(buses) + "</div>" +
          '<div class="card raised"><h3>' + t("overview.board") + "</h3>" + kv(boardPairs) + "</div>" +
          '<div class="card raised"><h3>' + t("overview.alarms") + " (" + alarms.length + ")</h3>" + alarmRows + "</div></div>";
      });
    },
    inputs: function () {
      return api("GET", "/api/v1/tags").then(need).then(function (tags) {
        var rows = tags.filter(function (tag) { return kindOf(tag.name) === "DI"; }).map(function (tag) {
          var p = pointInfo(tag.name);
          return "<tr><td>" + lamp(tag) + esc(tag.name) + "</td><td>" + esc(p.description) + "</td><td>" + esc(p.location) + "</td><td>" + fmtValue(tag) + "</td><td>" + quality(tag.quality) + "</td></tr>";
        });
        return '<div class="section-header">' + t("inputs.title") + "</div>" + table([t("col.address"), t("col.description"), t("col.location"), t("col.value"), t("col.quality")], rows);
      });
    },
    outputs: function () {
      return Promise.all([api("GET", "/api/v1/tags"), api("GET", "/api/v1/session")]).then(function (r) {
        var tags = need(r[0]); me = need(r[1]);
        $("status-local").classList.toggle("hidden", me.remote_allowed);
        var control = canControl();
        var byTarget = {};
        (points.commands || []).forEach(function (c) { (byTarget[c.target] = byTarget[c.target] || []).push(c); });
        function buttons(target) {
          var cmds = byTarget[target] || [];
          if (!cmds.length) { return '<span class="muted">-</span>'; }
          if (!levelAtLeast("Operator")) { return '<span class="muted">' + t("cmd.no_rights") + "</span>"; }
          return '<span class="row-actions">' + cmds.map(function (c) {
            var label = c.action === "CLOSE" ? t("cmd.close") : c.action === "OPEN" ? t("cmd.open") : esc(c.action);
            return '<button data-cmd-target="' + esc(c.target) + '" data-cmd-action="' + esc(c.action) + '"' + (control ? "" : " disabled") + ">" + label + "</button>";
          }).join("") + "</span>";
        }
        var apparatusRows = (points.apparatuses || []).filter(function (a) { return a.command && a.command.length; }).map(function (a) {
          var fb = a.feedback && a.feedback.length ? tags.filter(function (tg) { return tg.name === a.feedback[0]; })[0] : null;
          return "<tr><td>" + (fb ? lamp(fb) : "") + esc(a.id) + "</td><td>" + esc(a.kind || a.behavior) + "</td><td>" + esc(a.command.join(", ")) + "</td><td>" + (fb ? fmtValue(fb) : "-") + "</td><td>" + buttons(a.id) + "</td></tr>";
        });
        var rows = tags.filter(function (tag) { return kindOf(tag.name) === "DO"; }).map(function (tag) {
          var p = pointInfo(tag.name);
          return "<tr><td>" + lamp(tag) + esc(tag.name) + "</td><td>" + esc(p.description) + "</td><td>" + fmtValue(tag) + "</td><td>" + quality(tag.quality) + "</td><td>" + buttons(tag.name) + "</td></tr>";
        });
        return (apparatusRows.length ? '<div class="section-header">' + t("col.name") + "</div>" +
          table([t("col.id"), t("col.model"), t("col.address"), t("col.state"), t("col.command")], apparatusRows) : "") +
          '<div class="section-header">' + t("outputs.title") + "</div>" + table([t("col.address"), t("col.description"), t("col.value"), t("col.quality"), t("col.command")], rows);
      });
    },
    analog: function () {
      return api("GET", "/api/v1/tags").then(need).then(function (tags) {
        var rows = tags.filter(function (tag) { return kindOf(tag.name) === "AI"; }).map(function (tag) {
          var p = pointInfo(tag.name), a = p.analog, shown = fmtValue(tag), unit = "";
          if (a && a.signal_type && a.signal_type !== "Wartość gotowa (bez przeliczania)" && typeof tag.value === "number") {
            var span = (a.raw_max - a.raw_min) || 1;
            var eng = (tag.value - a.raw_min) / span * (a.eng_max - a.eng_min) + a.eng_min;
            shown = eng.toFixed(a.decimals == null ? 1 : a.decimals) + ' <span class="muted">(' + tag.value.toFixed(3) + ")</span>";
            unit = a.unit || "";
          }
          return "<tr><td>" + esc(tag.name) + "</td><td>" + esc(p.description) + "</td><td class=\"num\">" + shown + "</td><td>" + esc(unit) + "</td><td>" + quality(tag.quality) + "</td></tr>";
        });
        return '<div class="section-header">' + t("analog.title") + "</div>" + table([t("col.address"), t("col.description"), t("col.value"), t("col.unit"), t("col.quality")], rows);
      });
    },
    alarms: function () {
      return api("GET", "/api/v1/alarms").then(need).then(function (alarms) {
        if (!alarms.length) { return '<div class="section-header">' + t("alarms.title") + '</div><div class="ok">' + t("alarms.none") + "</div>"; }
        var rows = alarms.map(function (a) {
          return '<tr><td class="alarm">' + esc(a.id) + "</td><td>" + esc(a.message) + "</td><td>" + esc(a.priority) + "</td><td>" + esc(a.state) + "</td><td>" + new Date(a.activation_time * 1000).toLocaleString() + "</td></tr>";
        });
        return '<div class="section-header">' + t("alarms.title") + " (" + alarms.length + ")</div>" + table([t("col.id"), t("col.message"), t("col.priority"), t("col.state"), t("col.since")], rows);
      });
    },
    modules: function () {
      return Promise.all([api("GET", "/api/v1/modules"), api("GET", "/api/v1/tags?prefix=Device.")]).then(function (r) {
        var data = need(r[0]), tags = need(r[1]);
        function tagv(name) { var tg = tags.filter(function (x) { return x.name === name; })[0]; return tg ? tg.value : null; }
        var rows = data.modules.map(function (m) {
          var supply = m.catalog ? [tagv("Device." + m.id + ".Supply24V"), tagv("Device." + m.id + ".Supply5V"), tagv("Device." + m.id + ".Supply3V3")]
            .map(function (v) { return v == null ? "-" : Number(v).toFixed(2); }).join(" / ") : "-";
          var settings = m.catalog ? '<span class="' + (m.settings_state === "OK" ? "ok" : (m.settings_state === "MISMATCH" || m.settings_state === "TYPE_MISMATCH" ? "alarm" : "muted")) + '">' + esc(t("settings." + m.settings_state)) + "</span>" : "-";
          var fw = m.ident ? esc(m.ident.firmware) + " (" + esc(m.ident.model) + " rev. " + esc(m.ident.board_revision_letter) + ")" : "-";
          return "<tr><td>" + esc(m.id) + "</td><td>" + esc(m.model) + "</td><td>" + esc(m.bus) + "</td><td class=\"num\">" + esc(m.unit) + "</td><td>" +
            '<span class="' + (m.online ? "ok" : "alarm") + '">' + t(m.online ? "yes" : "no") + "</span></td><td>" + settings + "</td><td>" + fw + "</td><td class=\"num\">" + supply + "</td></tr>";
        });
        var buses = data.buses.map(function (b) { return "<div>" + t("overview.bus") + " <b>" + esc(b.bus) + "</b>: " + esc(b.transport) + " " + esc(b.port || b.host) +
          (b.unavailable_reason ? ' <span class="alarm">' + esc(b.unavailable_reason) + "</span>" : "") + "</div>"; }).join("");
        return '<div class="section-header">' + t("modules.title") + "</div>" + buses +
          table([t("col.id"), t("col.model"), t("col.bus"), t("col.unit_id"), t("col.online"), t("col.settings"), t("col.firmware"), t("col.supply")], rows);
      });
    },
    energy: function () {
      return Promise.all([api("GET", "/api/v1/energy"), api("GET", "/api/v1/session")]).then(function (r) {
        var e = need(r[0]); me = need(r[1]);
        if (!e || e.enabled === false || !e.mode) { return '<div class="section-header">' + t("energy.title") + '</div><div class="muted">' + t("energy.off") + "</div>"; }
        var control = canControl();
        var modes = (e.modes || ["MONITOR_ONLY", "MANUAL", "AUTOMATIC", "SAFE"]).map(function (m) { return '<option value="' + esc(m) + '"' + (m === e.mode ? " selected" : "") + ">" + esc(m) + "</option>"; }).join("");
        var loads = (e.loads || []).map(function (l) {
          var id = l.id;
          return "<tr><td>" + esc(l.name || id) + "</td><td>" + esc(l.power_w) + " W</td><td class=\"num\">" + esc(l.priority) + "</td><td>" + (l.on ? '<span class="ok">' + t("value.true") + "</span>" : t("value.false")) + "</td><td>" + esc(l.reason || "") + "</td>" +
            '<td class="row-actions"><button data-load="' + esc(id) + '" data-load-value="true"' + (control ? "" : " disabled") + ">" + t("energy.load.on") + '</button><button data-load="' + esc(id) + '" data-load-value="false"' + (control ? "" : " disabled") + ">" + t("energy.load.off") + '</button><button data-load="' + esc(id) + '" data-load-value="null"' + (control ? "" : " disabled") + ">" + t("energy.load.auto") + "</button></td></tr>";
        });
        var values = e.values || {};
        var balance = Object.keys(values).length ? kv(Object.keys(values).map(function (k) { return [k, esc(values[k]) + ((e.calculated || []).indexOf(k) >= 0 ? ' <span class="muted">(calc)</span>' : "")]; })) : "";
        return '<div class="section-header">' + t("energy.title") + "</div>" +
          '<div class="card raised">' + kv([[t("energy.mode"), '<select id="energy-mode">' + modes + '</select> <button id="energy-set-mode"' + (control ? "" : " disabled") + ">" + t("energy.set_mode") + "</button>"]]) + "</div>" +
          (balance ? '<div class="section-header">' + t("energy.balance") + "</div>" + balance : "") +
          '<div class="section-header">' + t("energy.loads") + "</div>" + table([t("col.name"), "P", t("col.priority"), t("col.state"), t("col.message"), t("col.command")], loads);
      });
    },
    accounts: function () {
      return api("GET", "/api/v1/accounts").then(need).then(function (data) {
        var rows = data.accounts.map(function (a) {
          return "<tr><td>" + esc(a.id) + "</td><td>" + esc(a.name) + "</td><td>" + esc(a.level) + "</td><td>" + t(a.enabled ? "yes" : "no") + "</td><td>" + t(a.has_pin ? "accounts.has" : "accounts.hasnt") +
            "</td><td>" + t(a.has_remote_token ? "accounts.has" : "accounts.hasnt") + "</td><td>" + t(a.has_password ? "accounts.has" : "accounts.hasnt") + "</td><td class=\"num\">" + esc(a.sessions) +
            '</td><td class="row-actions"><input type="password" data-pw-for="' + esc(a.id) + '" placeholder="' + esc(t("accounts.new_password")) + '" autocomplete="new-password"> <button data-set-pw="' + esc(a.id) + '">' + t("accounts.set_password") + "</button></td></tr>";
        });
        return '<div class="section-header">' + t("accounts.title") + '</div><div class="muted">' + t("accounts.hint") + "</div>" +
          table([t("col.id"), t("col.name"), t("col.level"), t("col.enabled"), t("col.pin"), t("col.token"), t("col.password"), t("col.sessions"), t("col.command")], rows);
      });
    }
  };

  // --- commands: one road only, POST /api/v1/commands, with a confirmation ------------------------
  function wireButtons() {
    document.querySelectorAll("button[data-cmd-target]").forEach(function (b) {
      b.addEventListener("click", function () {
        var target = b.getAttribute("data-cmd-target"), action = b.getAttribute("data-cmd-action");
        if (!window.confirm(t("cmd.confirm", {command: action, target: target}))) { return; }
        api("POST", "/api/v1/commands", {device_tag: target, command: action}).then(function (r) {
          if (r.ok) { message(t("cmd.sent", {state: r.data.state}), "okmsg"); }
          else {
            var d = r.data && r.data.detail;
            var reason = d && d.reasons ? d.reasons.join("; ") : (d && d.reason) || (typeof d === "string" ? d : JSON.stringify(d));
            message(t("cmd.refused", {reason: reason}), "error");
          }
          setTimeout(refresh, 300);
        });
      });
    });
    document.querySelectorAll("button[data-load]").forEach(function (b) {
      b.addEventListener("click", function () {
        var id = b.getAttribute("data-load"), raw = b.getAttribute("data-load-value");
        var value = raw === "null" ? null : raw === "true";
        if (!window.confirm(t("cmd.confirm", {command: b.textContent, target: id}))) { return; }
        api("POST", "/api/v1/energy/loads/" + encodeURIComponent(id), {value: value}).then(function (r) {
          if (r.ok) { message(t("cmd.sent", {state: "OK"}), "okmsg"); }
          else { var d = r.data && r.data.detail; message(t("cmd.refused", {reason: (d && d.reason) || JSON.stringify(d)}), "error"); }
          setTimeout(refresh, 300);
        });
      });
    });
    var setMode = $("energy-set-mode");
    if (setMode) {
      setMode.addEventListener("click", function () {
        var mode = $("energy-mode").value;
        if (!window.confirm(t("cmd.confirm", {command: mode, target: t("energy.mode")}))) { return; }
        api("POST", "/api/v1/energy/mode", {mode: mode}).then(function (r) {
          if (r.ok) { message(t("cmd.sent", {state: mode}), "okmsg"); }
          else { var d = r.data && r.data.detail; message(t("cmd.refused", {reason: (d && d.reason) || JSON.stringify(d)}), "error"); }
          setTimeout(refresh, 300);
        });
      });
    }
    document.querySelectorAll("button[data-set-pw]").forEach(function (b) {
      b.addEventListener("click", function () {
        var id = b.getAttribute("data-set-pw");
        var input = document.querySelector('input[data-pw-for="' + id + '"]');
        api("PUT", "/api/v1/accounts/" + encodeURIComponent(id) + "/password", {password: input.value}).then(function (r) {
          input.value = "";
          if (r.ok) { message(t("accounts.saved"), "okmsg"); }
          else { var d = r.data && r.data.detail; message((d && d.reason) || (typeof d === "string" ? d : JSON.stringify(d)), "error"); }
          setTimeout(refresh, 300);
        });
      });
    });
  }

  fetch("i18n.json", {credentials: "same-origin"}).then(function (r) { return r.json(); }).then(function (data) {
    I18N = data;
    applyI18n();
    whoami();
  });
})();
