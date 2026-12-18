(function () {
  "use strict";

  // Uses same origin when served by Flask, or falls back to http://127.0.0.1:5000 if opened as file://
  const API_BASE = window.location.protocol === "file:" ? "http://127.0.0.1:5000" : "";
  let cachedState = null;

  function el(id) {
    return document.getElementById(id);
  }

  function esc(v) {
    if (v === null || v === undefined) return "";
    return String(v)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function showError(msg) {
    el("error-message").textContent = msg;
    el("error-box").classList.remove("d-none");
  }

  function hideError() {
    el("error-box").classList.add("d-none");
  }

  async function api(method, path, payload) {
    const opts = { method: method, headers: {} };
    if (payload !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(payload);
    }
    const res = await fetch(API_BASE + path, opts);
    const data = await res.json().catch(function () { return {}; });
    if (!res.ok) {
      throw new Error(data.error || ("Server error (HTTP " + res.status + ")"));
    }
    return data;
  }

  async function loadDashboard() {
    try {
      const data = await api("GET", "/api/inventory");
      cachedState = data;
      el("live-pill").className = "badge rounded-pill text-bg-success px-3 py-2 font-monospace";
      el("live-pill").textContent = "● LIVE SQLITE SYNC";
      renderAll(data);
    } catch (err) {
      el("live-pill").className = "badge rounded-pill text-bg-danger px-3 py-2 font-monospace";
      el("live-pill").textContent = "● BACKEND OFFLINE";
      showError("Cannot connect to Flask API: " + err.message);
    }
  }

  function renderAll(data) {
    el("last-updated").textContent = (data.business && data.business.last_updated) || "--";
    renderAlerts(data.alerts || []);
    renderSummaryCards(data.summary || {});
    renderInventory(data.inventory || []);
    renderShipments(data.shipments || []);
    renderEmployees(data.employees || []);
    renderActivity(data.activity_log || []);
    renderBatches(data.batches || []);
  }

  function renderAlerts(alerts) {
    const box = el("alert-banner-stack");
    if (!alerts.length) {
      box.innerHTML =
        '<div class="alert alert-success border-success mb-0 d-flex justify-content-between align-items-center">' +
          '<span><strong>ALL ASSEMBLY LINES HEALTHY:</strong> All EV components are above minimum thresholds and shipments are on schedule.</span>' +
          '<span class="badge text-bg-success font-monospace">NOMINAL</span>' +
        '</div>';
      return;
    }

    box.innerHTML = alerts.map(function (a) {
      const isCrit = a.severity === "CRITICAL";
      const cls = isCrit
        ? "critical-stoppage-banner p-3 mb-2"
        : (a.severity === "HIGH" ? "alert alert-warning border-warning mb-2" : "alert alert-info border-info mb-2");

      return '<div class="' + cls + '" role="alert">' +
        '<div class="d-flex flex-wrap align-items-center justify-content-between gap-2">' +
          '<div>' +
            '<span class="badge ' + (isCrit ? 'text-bg-light text-danger' : 'text-bg-dark') + ' me-2 font-monospace">' + esc(a.severity) + '</span>' +
            '<strong>' + esc(a.title) + '</strong>' +
            '<div class="small mt-1">' + esc(a.message) + '</div>' +
          '</div>' +
        '</div>' +
      '</div>';
    }).join("");
  }

  function renderSummaryCards(summary) {
    el("card-total-stock").textContent = summary.total_stock ?? "--";
    el("card-scooters-built").textContent = summary.scooters_built ?? 0;
    el("card-low-stock").textContent = summary.low_stock_count ?? 0;
    el("card-delayed-shipments").textContent = (summary.delayed_shipments ?? 0) + " Delayed";
    el("card-staff-present").textContent = (summary.present_staff ?? 0) + " / " + (summary.total_staff ?? 0) + " Present";

    const riskBox = el("card-risk-box");
    if (summary.low_stock_count > 0) {
      riskBox.classList.add("border-danger");
      el("card-low-stock").className = "display-6 fw-bold font-monospace text-danger my-1";
      el("card-risk-sub").textContent = "CRITICAL LINE-STOPPAGE RISK ACTIVE!";
    } else {
      riskBox.classList.remove("border-danger");
      el("card-low-stock").className = "display-6 fw-bold font-monospace text-success my-1";
      el("card-risk-sub").textContent = "All components above minimum threshold";
    }

    const supBox = el("card-supply-box");
    if (summary.delayed_shipments > 0) {
      supBox.classList.add("border-warning");
      el("card-delayed-shipments").className = "display-6 fw-bold font-monospace text-warning my-1";
    } else {
      supBox.classList.remove("border-warning");
      el("card-delayed-shipments").className = "display-6 fw-bold font-monospace text-light my-1";
    }
  }

  function renderInventory(items) {
    const search = (el("filter-search").value || "").toLowerCase().trim();
    const cat = el("filter-category").value;

    const filtered = items.filter(function (c) {
      const mSearch = !search || c.name.toLowerCase().includes(search) || c.sku.toLowerCase().includes(search);
      const mCat = cat === "ALL" || c.category === cat;
      return mSearch && mCat;
    });

    el("inventory-tbody").innerHTML = filtered.map(function (c) {
      const isBelow = c.quantity < c.min_level;
      const isAtMin = c.quantity === c.min_level;
      const badge = isBelow
        ? '<span class="badge text-bg-danger font-monospace">CRITICAL RISK</span>'
        : (isAtMin
          ? '<span class="badge text-bg-warning font-monospace">AT MINIMUM</span>'
          : '<span class="badge text-bg-success font-monospace">HEALTHY</span>');

      return '<tr class="' + (isBelow ? 'table-danger' : '') + '">' +
        '<td class="ps-3 font-monospace text-info fw-semibold">' + esc(c.sku) + '</td>' +
        '<td class="fw-semibold">' + esc(c.name) + '</td>' +
        '<td class="text-secondary">' + esc(c.category) + '</td>' +
        '<td class="font-monospace fw-bold fs-6">' + c.quantity + ' <small class="text-secondary fw-normal">' + esc(c.unit) + '</small></td>' +
        '<td class="font-monospace text-secondary">' + c.min_level + ' ' + esc(c.unit) + '</td>' +
        '<td>' + badge + '</td>' +
        '<td class="text-end pe-3 text-nowrap">' +
          '<button class="btn btn-sm btn-outline-danger font-monospace fw-bold me-1" data-stock-id="' + c.id + '" data-change="-1">-</button>' +
          '<button class="btn btn-sm btn-outline-success font-monospace fw-bold me-1" data-stock-id="' + c.id + '" data-change="1">+</button>' +
          '<button class="btn btn-sm btn-success font-monospace" data-stock-id="' + c.id + '" data-change="5">+5</button>' +
        '</td>' +
      '</tr>';
    }).join("") || '<tr><td colspan="7" class="text-center text-secondary py-4">No matching components found.</td></tr>';
  }

  function renderShipments(shipments) {
    el("shipments-tbody").innerHTML = shipments.map(function (s) {
      const isDelayed = s.status === "Delayed";
      const badgeCls = isDelayed ? "text-bg-danger" : (s.status === "Delivered" ? "text-bg-success" : "text-bg-info");
      return '<tr class="' + (isDelayed ? 'table-danger' : '') + '">' +
        '<td class="ps-3 font-monospace fw-bold">' + esc(s.order_code) + '</td>' +
        '<td><div class="fw-semibold">' + esc(s.supplier) + '</div><div class="text-secondary">' + esc(s.supplier_location) + '</div></td>' +
        '<td>' + esc(s.component_name) + '</td>' +
        '<td class="font-monospace fw-bold">' + s.quantity + '</td>' +
        '<td><span class="badge ' + badgeCls + '">' + esc(s.status) + '</span>' +
          (s.delay_reason ? '<div class="text-danger small mt-1">' + esc(s.delay_reason) + '</div>' : '') +
        '</td>' +
        '<td class="text-end pe-3">' +
          '<select class="form-select form-select-sm bg-dark text-light border-ev shipment-select" data-shipment-id="' + s.id + '">' +
            '<option value="Processing"' + (s.status === "Processing" ? " selected" : "") + '>Processing</option>' +
            '<option value="Dispatched"' + (s.status === "Dispatched" ? " selected" : "") + '>Dispatched</option>' +
            '<option value="In Transit"' + (s.status === "In Transit" ? " selected" : "") + '>In Transit</option>' +
            '<option value="Delayed"' + (s.status === "Delayed" ? " selected" : "") + '>Delayed</option>' +
            '<option value="Delivered"' + (s.status === "Delivered" ? " selected" : "") + '>Delivered</option>' +
          '</select>' +
        '</td>' +
      '</tr>';
    }).join("");
  }

  function renderEmployees(employees) {
    el("employees-tbody").innerHTML = employees.map(function (e) {
      const isPresent = e.status === "Present";
      return '<tr>' +
        '<td class="ps-3"><div class="fw-semibold">' + esc(e.name) + '</div><div class="text-secondary font-monospace">' + esc(e.emp_code) + '</div></td>' +
        '<td><div>' + esc(e.department) + '</div><div class="text-secondary">' + esc(e.shift) + '</div></td>' +
        '<td><span class="badge ' + (isPresent ? 'text-bg-success' : 'text-bg-secondary') + '">' + esc(e.status) + '</span>' +
          '<div class="text-secondary font-monospace small">' + esc(e.check_in) + '</div></td>' +
        '<td class="text-end pe-3">' +
          '<button class="btn btn-sm btn-outline-info" data-emp-toggle="' + e.id + '">Toggle</button>' +
        '</td>' +
      '</tr>';
    }).join("");
  }

  function renderActivity(logs) {
    el("activity-badge").textContent = logs.length + " logs";
    el("activity-list").innerHTML = logs.map(function (l) {
      return '<div class="activity-row d-flex justify-content-between align-items-start gap-2">' +
        '<div>' +
          '<span class="badge text-bg-dark border border-ev font-monospace me-2">' + esc(l.action) + '</span>' +
          '<span class="small">' + esc(l.details) + '</span>' +
        '</div>' +
        '<span class="text-secondary font-monospace small text-nowrap">' + esc(l.timestamp.slice(11)) + '</span>' +
      '</div>';
    }).join("") || '<div class="text-secondary small">No activity recorded yet.</div>';
  }

  function renderBatches(batches) {
    el("batches-list").innerHTML = batches.map(function (b) {
      return '<div class="activity-row d-flex justify-content-between align-items-center">' +
        '<div>' +
          '<strong class="text-info font-monospace">' + esc(b.batch_code) + '</strong>' +
          '<span class="small ms-2">' + b.scooters_built + ' Electric Scooters (-' + b.battery_deducted + ' Battery Packs)</span>' +
        '</div>' +
        '<span class="text-secondary font-monospace small">' + esc(b.created_at.slice(11)) + '</span>' +
      '</div>';
    }).join("") || '<div class="text-secondary small">No production batches completed yet. Click "Complete Batch (5 Scooters)" above to start the WOW demo.</div>';
  }

  // Event handlers
  el("btn-close-error").addEventListener("click", hideError);

  el("filter-search").addEventListener("input", function () {
    if (cachedState) renderInventory(cachedState.inventory || []);
  });
  el("filter-category").addEventListener("change", function () {
    if (cachedState) renderInventory(cachedState.inventory || []);
  });

  el("btn-batch-5").addEventListener("click", async function () {
    hideError();
    try {
      const updated = await api("POST", "/api/batch", { scooters: 5, battery_deduct: 5 });
      cachedState = updated;
      renderAll(updated);
    } catch (err) {
      showError(err.message);
    }
  });

  el("btn-batch-6").addEventListener("click", async function () {
    hideError();
    try {
      const updated = await api("POST", "/api/batch", { scooters: 6, battery_deduct: 6 });
      cachedState = updated;
      renderAll(updated);
    } catch (err) {
      showError(err.message);
    }
  });

  el("btn-reset").addEventListener("click", async function () {
    hideError();
    try {
      const updated = await api("POST", "/api/reset", {});
      cachedState = updated;
      renderAll(updated);
    } catch (err) {
      showError(err.message);
    }
  });

  document.body.addEventListener("click", async function (e) {
    const stockBtn = e.target.closest("[data-stock-id]");
    if (stockBtn) {
      hideError();
      const id = Number(stockBtn.getAttribute("data-stock-id"));
      const change = Number(stockBtn.getAttribute("data-change"));
      try {
        const updated = await api("POST", "/api/stock", { id: id, change: change });
        cachedState = updated;
        renderAll(updated);
      } catch (err) {
        showError(err.message);
      }
      return;
    }

    const empBtn = e.target.closest("[data-emp-toggle]");
    if (empBtn) {
      hideError();
      const empId = empBtn.getAttribute("data-emp-toggle");
      try {
        const updated = await api("POST", "/api/employees/" + encodeURIComponent(empId) + "/toggle", {});
        cachedState = updated;
        renderAll(updated);
      } catch (err) {
        showError(err.message);
      }
    }
  });

  document.body.addEventListener("change", async function (e) {
    const shipSel = e.target.closest(".shipment-select");
    if (shipSel) {
      hideError();
      const id = shipSel.getAttribute("data-shipment-id");
      const status = shipSel.value;
      try {
        const updated = await api("POST", "/api/shipments/" + encodeURIComponent(id) + "/status", { status: status });
        cachedState = updated;
        renderAll(updated);
      } catch (err) {
        showError(err.message);
      }
    }
  });

  loadDashboard();
})();
