(() => {
  "use strict";

  const VIEW_META = {
    dashboard: {
      title: "Resumen",
      subtitle: "Estado general de alimentos y mascotas"
    },
    inventory: {
      title: "Inventario",
      subtitle: "Gestiona alimentos, productos para mascotas y existencias"
    },
    sales: {
      title: "Ventas y facturas",
      subtitle: "Empresas clientes, productos entregados, fechas y facturación"
    },
    movements: {
      title: "Movimientos",
      subtitle: "Historial de entradas, salidas y ajustes (Kardex)"
    },
    categories: {
      title: "Categorías",
      subtitle: "Organización por línea: Alimentos y Mascotas"
    }
  };

  let state = loadState();
  let currentView = "dashboard";
  let inventoryLayout = "table";
  let pendingConfirm = null;

  const filters = {
    invLine: "",
    invSearch: "",
    invCategory: "",
    invStatus: "",
    invSort: "name-asc",
    salesSearch: "",
    salesBilling: "",
    salesDelivery: "",
    salesSort: "date-asc",
    movSearch: "",
    movType: ""
  };

  // Helpers
  const $ = (id) => document.getElementById(id);

  const moneyFmt = new Intl.NumberFormat("es-ES", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 2
  });

  const numFmt = new Intl.NumberFormat("es-ES");

  function formatMoney(value) {
    return moneyFmt.format(Number(value) || 0);
  }

  function formatDateTime(iso) {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "—";
    return d.toLocaleString("es-ES", {
      day: "2-digit",
      month: "short",
      hour: "2-digit",
      minute: "2-digit"
    });
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function uid(prefix) {
    return `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`;
  }

  function getStockStatus(product) {
    if (product.stock <= 0) return { key: "out", label: "Agotado" };
    if (product.stock <= product.minStock) return { key: "low", label: "Stock bajo" };
    return { key: "ok", label: "En stock" };
  }

  function getStockPercent(product) {
    const target = Math.max(product.minStock * 2, 10);
    return Math.min(100, Math.round((product.stock / target) * 100));
  }

  function showToast(message, type = "ok") {
    const stack = $("toastStack");
    const el = document.createElement("div");
    el.className = `toast ${type === "error" ? "error" : ""}`;
    el.textContent = message;
    stack.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transform = "translateY(8px)";
      el.style.transition = "opacity 0.2s ease, transform 0.2s ease";
      setTimeout(() => el.remove(), 220);
    }, 2800);
  }

  function persistAndRender() {
    saveState(state);
    renderAll();
  }

  // Tema claro / oscuro
  function initTheme() {
    const saved = localStorage.getItem(THEME_KEY) || "light";
    document.documentElement.setAttribute("data-theme", saved);
  }

  function toggleTheme() {
    const current = document.documentElement.getAttribute("data-theme");
    const next = current === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem(THEME_KEY, next);
  }

  // Navegación
  function switchView(viewName) {
    if (!VIEW_META[viewName]) return;
    currentView = viewName;

    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.view === viewName);
    });
    document.querySelectorAll(".view").forEach((sec) => {
      sec.classList.toggle("active", sec.id === `view-${viewName}`);
    });

    $("pageTitle").textContent = VIEW_META[viewName].title;
    $("pageSubtitle").textContent = VIEW_META[viewName].subtitle;

    closeMobileSidebar();
    renderAll();
  }

  function openMobileSidebar() {
    $("sidebar").classList.add("open");
    $("sidebarBackdrop").classList.add("open");
  }

  function closeMobileSidebar() {
    $("sidebar").classList.remove("open");
    $("sidebarBackdrop").classList.remove("open");
  }

  // Modales
  function openModal(id) {
    $(id).hidden = false;
  }

  function closeModal(id) {
    $(id).hidden = true;
    if (id === "confirmModal") pendingConfirm = null;
  }

  function askConfirm(title, message, onConfirm, confirmLabel = "Eliminar") {
    $("confirmModalTitle").textContent = title;
    $("confirmModalText").textContent = message;
    $("confirmModalBtn").textContent = confirmLabel;
    pendingConfirm = onConfirm;
    openModal("confirmModal");
  }

  // Selects dinámicos de categorías y productos
  function syncCategorySelects() {
    const invFilter = $("invCategoryFilter");
    const prevFilter = filters.invCategory;
    invFilter.innerHTML = `<option value="">Todas las categorías</option>` +
      state.categories.map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("");
    invFilter.value = state.categories.includes(prevFilter) ? prevFilter : "";

    const prodCat = $("prodCategory");
    const prevProd = prodCat.value;
    prodCat.innerHTML = state.categories
      .map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`)
      .join("");
    if (state.categories.includes(prevProd)) prodCat.value = prevProd;
  }

  function syncAlertBadge() {
    const alerts = state.products.filter((p) => p.stock <= p.minStock).length;
    const badge = $("navAlertBadge");
    badge.hidden = alerts === 0;
    badge.textContent = String(alerts);

    const unpaid = (state.sales || []).filter((s) => s.billingStatus !== "pagada").length;
    const salesBadge = $("navSalesBadge");
    if (salesBadge) {
      salesBadge.hidden = unpaid === 0;
      salesBadge.textContent = String(unpaid);
    }
  }

  // Helpers de fechas y ventas a empresas
  function getTodayYmd() {
    const d = new Date();
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
  }

  function formatShortDate(ymd) {
    if (!ymd || !/^\d{4}-\d{2}-\d{2}$/.test(ymd)) return "—";
    const [y, m, d] = ymd.split("-").map(Number);
    const date = new Date(y, m - 1, d);
    return date.toLocaleDateString("es-ES", {
      day: "2-digit",
      month: "short",
      year: "numeric"
    });
  }

  function getEffectiveDeliveryStatus(sale) {
    if (sale.deliveryStatus === "entregada") return { key: "entregada", label: "Entregada" };
    if (sale.deliveryDate && sale.deliveryDate < getTodayYmd()) {
      return { key: "atrasada", label: "Atrasada" };
    }
    return { key: "programada", label: "Programada" };
  }

  const BILLING_LABELS = {
    pendiente: "Pendiente",
    emitida: "Emitida",
    pagada: "Pagada"
  };

  function nextInvoiceNumber() {
    const year = new Date().getFullYear();
    let maxNum = 0;
    (state.sales || []).forEach((s) => {
      const m = String(s.invoiceNumber || "").match(/(\d+)\s*$/);
      if (m) maxNum = Math.max(maxNum, Number(m[1]));
    });
    return `FAC-${year}-${String(maxNum + 1).padStart(3, "0")}`;
  }

  function syncCompanySuggestions() {
    const datalist = $("companySuggestions");
    if (!datalist) return;
    const companies = [...new Set((state.sales || []).map((s) => s.company).filter(Boolean))].sort((a, b) => a.localeCompare(b, "es"));
    datalist.innerHTML = companies.map((c) => `<option value="${escapeHtml(c)}"></option>`).join("");
  }

  function openSaleModal(saleId = null) {
    syncCompanySuggestions();
    const form = $("saleForm");
    form.reset();

    const select = $("saleProduct");
    const sortedProducts = state.products.slice().sort((a, b) => a.name.localeCompare(b.name, "es"));
    select.innerHTML = sortedProducts
      .map((p) => `<option value="${escapeHtml(p.id)}">${escapeHtml(p.name)} (${escapeHtml(p.sku)}) — ${p.stock} ${escapeHtml(p.unit)}</option>`)
      .join("");

    if (saleId) {
      const sale = (state.sales || []).find((s) => s.id === saleId);
      if (!sale) return;
      $("saleModalTitle").textContent = "Editar venta / factura";
      $("saleSubmitBtn").textContent = "Actualizar venta";
      $("saleId").value = sale.id;
      $("saleCompany").value = sale.company;
      $("saleInvoice").value = sale.invoiceNumber;
      $("saleDeliveryDate").value = sale.deliveryDate || getTodayYmd();
      if (sortedProducts.some((p) => p.id === sale.productId)) {
        select.value = sale.productId;
      } else {
        const opt = document.createElement("option");
        opt.value = sale.productId || "";
        opt.textContent = `${sale.productName} (${sale.sku}) — eliminado`;
        select.prepend(opt);
        select.value = opt.value;
      }
      $("saleQty").value = sale.qty;
      $("salePrice").value = sale.unitPrice.toFixed(2);
      $("saleDeliveryStatus").value = sale.deliveryStatus;
      $("saleBillingStatus").value = sale.billingStatus;
      $("saleNotes").value = sale.notes || "";
      $("saleDeductStockWrap").hidden = true;
    } else {
      if (sortedProducts.length === 0) {
        showToast("Primero agrega al menos un producto al inventario.", "error");
        return;
      }
      $("saleModalTitle").textContent = "Nueva venta / factura";
      $("saleSubmitBtn").textContent = "Guardar venta";
      $("saleId").value = "";
      $("saleInvoice").value = nextInvoiceNumber();
      $("saleDeliveryDate").value = getTodayYmd();
      $("saleQty").value = 1;
      $("salePrice").value = sortedProducts[0].price.toFixed(2);
      $("saleDeliveryStatus").value = "programada";
      $("saleBillingStatus").value = "emitida";
      $("saleDeductStock").checked = true;
      $("saleDeductStockWrap").hidden = false;
    }

    updateSalePreview();
    openModal("saleModal");
    setTimeout(() => $("saleCompany").focus(), 40);
  }

  function updateSalePreview() {
    const qty = Math.max(0, Number($("saleQty").value) || 0);
    const price = Math.max(0, Number($("salePrice").value) || 0);
    const prod = state.products.find((p) => p.id === $("saleProduct").value);
    const unitTxt = prod ? ` ${prod.unit}` : "";
    const stockNote = prod && !$("saleId").value && $("saleDeductStock").checked && qty > prod.stock
      ? ` · Atención: stock actual ${prod.stock}${unitTxt}`
      : "";
    $("saleTotalPreview").textContent = `Total a facturar: ${formatMoney(qty * price)}${stockNote}`;
  }

  function exportSalesCsv() {
    const headers = ["Factura", "Empresa Cliente", "Producto", "SKU", "Cantidad", "Unidad", "Precio Unit.", "Total", "Fecha de Entrega", "Estado Entrega", "Estado Facturación", "Notas"];
    const rows = (state.sales || []).map((s) => [
      s.invoiceNumber,
      s.company,
      s.productName,
      s.sku,
      s.qty,
      s.unit || "und",
      Number(s.unitPrice).toFixed(2),
      Number(s.total).toFixed(2),
      s.deliveryDate || "",
      getEffectiveDeliveryStatus(s).label,
      BILLING_LABELS[s.billingStatus] || s.billingStatus,
      s.notes || ""
    ]);

    const escapeCsv = (val) => `"${String(val).replaceAll('"', '""')}"`;
    const csv = "\uFEFF" + [headers, ...rows].map((r) => r.map(escapeCsv).join(";")).join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `bodega-ventas-facturas-${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    showToast("Ventas y facturas exportadas a CSV");
  }

  // Operaciones de negocio
  function applyStockMovement(productId, type, qty, note) {
    const product = state.products.find((p) => p.id === productId);
    if (!product) return false;

    const amount = Number(qty);
    if (!Number.isFinite(amount) || amount < 0) return false;

    const prev = product.stock;
    let next = prev;

    if (type === "in") {
      if (amount <= 0) return false;
      next = prev + amount;
    } else if (type === "out") {
      if (amount <= 0) return false;
      if (amount > prev) {
        showToast(`Stock insuficiente. Disponible: ${prev} ${product.unit}.`, "error");
        return false;
      }
      next = prev - amount;
    } else if (type === "adjust") {
      next = amount;
    }

    product.stock = next;
    state.movements.unshift({
      id: uid("m"),
      productId: product.id,
      productName: product.name,
      sku: product.sku,
      type,
      qty: amount,
      previousStock: prev,
      newStock: next,
      note: note?.trim() || (type === "in" ? "Entrada manual" : type === "out" ? "Salida manual" : "Ajuste de conteo"),
      date: new Date().toISOString()
    });

    return true;
  }

  function quickAdjust(productId, delta) {
    const type = delta > 0 ? "in" : "out";
    const ok = applyStockMovement(productId, type, Math.abs(delta), "Ajuste rápido desde inventario");
    if (ok) {
      showToast(delta > 0 ? "Entrada (+1) registrada" : "Salida (-1) registrada");
      persistAndRender();
    }
  }

  function openProductModal(productId = null) {
    syncCategorySelects();
    const form = $("productForm");
    form.reset();

    if (productId) {
      const p = state.products.find((item) => item.id === productId);
      if (!p) return;
      $("productModalTitle").textContent = "Editar producto";
      $("productSubmitBtn").textContent = "Actualizar producto";
      $("prodId").value = p.id;
      $("prodName").value = p.name;
      $("prodSku").value = p.sku;
      $("prodCategory").value = p.category;
      $("prodStock").value = p.stock;
      $("prodMinStock").value = p.minStock;
      $("prodPrice").value = p.price;
      $("prodUnit").value = p.unit;
      $("prodSupplier").value = p.supplier || "";
      $("prodLocation").value = p.location || "";
    } else {
      $("productModalTitle").textContent = "Nuevo producto";
      $("productSubmitBtn").textContent = "Guardar producto";
      $("prodId").value = "";
      $("prodStock").value = 0;
      $("prodMinStock").value = 5;
      $("prodUnit").value = "und";
    }

    openModal("productModal");
    setTimeout(() => $("prodName").focus(), 40);
  }

  function openMovementModal(productId = null, defaultType = "in") {
    if (state.products.length === 0) {
      showToast("Primero agrega al menos un producto.", "error");
      return;
    }

    const select = $("movProduct");
    select.innerHTML = state.products
      .slice()
      .sort((a, b) => a.name.localeCompare(b.name, "es"))
      .map((p) => `<option value="${escapeHtml(p.id)}">${escapeHtml(p.name)} (${escapeHtml(p.sku)}) — ${p.stock} ${escapeHtml(p.unit)}</option>`)
      .join("");

    if (productId && state.products.some((p) => p.id === productId)) {
      select.value = productId;
    }

    $("movType").value = defaultType;
    $("movQty").value = defaultType === "adjust" ? 0 : 1;
    $("movNote").value = "";
    updateMovementPreview();
    openModal("movementModal");
    setTimeout(() => $("movQty").focus(), 40);
  }

  function updateMovementPreview() {
    const product = state.products.find((p) => p.id === $("movProduct").value);
    const type = $("movType").value;
    const rawQty = Number($("movQty").value);
    const qty = Number.isFinite(rawQty) ? Math.max(0, Math.floor(rawQty)) : 0;

    if (!product) {
      $("movStockPreview").textContent = "";
      return;
    }

    if (type === "adjust") {
      $("movQtyLabel").textContent = "Nuevo stock final *";
      $("movQty").min = "0";
      $("movStockPreview").textContent = `Stock actual: ${product.stock} ${product.unit}  →  Stock final: ${qty} ${product.unit}`;
    } else if (type === "in") {
      $("movQtyLabel").textContent = "Cantidad a ingresar *";
      $("movQty").min = "1";
      $("movStockPreview").textContent = `Stock actual: ${product.stock} ${product.unit}  →  Nuevo stock: ${product.stock + qty} ${product.unit}`;
    } else {
      $("movQtyLabel").textContent = "Cantidad a retirar *";
      $("movQty").min = "1";
      const result = product.stock - qty;
      $("movStockPreview").textContent = result < 0
        ? `Atención: solo hay ${product.stock} ${product.unit} disponibles.`
        : `Stock actual: ${product.stock} ${product.unit}  →  Nuevo stock: ${result} ${product.unit}`;
    }
  }

  // Exportación CSV compatible con Excel
  function exportCsv() {
    const headers = ["SKU", "Línea", "Producto", "Categoría", "Stock", "Stock Mínimo", "Unidad", "Precio Unit.", "Valor Total", "Proveedor", "Ubicación", "Estado"];
    const rows = state.products.map((p) => {
      const line = getCategoryLine(state, p.category) === "mascotas" ? "Mascotas" : "Alimentos";
      const status = getStockStatus(p).label;
      const total = (p.stock * p.price).toFixed(2);
      return [
        p.sku,
        line,
        p.name,
        p.category,
        p.stock,
        p.minStock,
        p.unit,
        p.price.toFixed(2),
        total,
        p.supplier || "",
        p.location || "",
        status
      ];
    });

    const escapeCsv = (val) => `"${String(val).replaceAll('"', '""')}"`;
    const csv = "\uFEFF" + [headers, ...rows].map((r) => r.map(escapeCsv).join(";")).join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `bodega-inventario-${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    showToast("Inventario exportado a CSV");
  }

  // Renderizado: Dashboard
  function renderDashboard() {
    const container = $("view-dashboard");
    const totalSkus = state.products.length;
    const totalUnits = state.products.reduce((sum, p) => sum + p.stock, 0);
    const totalValue = state.products.reduce((sum, p) => sum + p.stock * p.price, 0);
    const lowProducts = state.products.filter((p) => p.stock > 0 && p.stock <= p.minStock);
    const outProducts = state.products.filter((p) => p.stock <= 0);
    const alertProducts = [...outProducts, ...lowProducts].slice(0, 6);

    // Agrupar por línea (Alimentos vs Mascotas)
    const summarizeLine = (lineKey) => {
      const items = state.products.filter((p) => getCategoryLine(state, p.category) === lineKey);
      return {
        skus: items.length,
        units: items.reduce((s, p) => s + p.stock, 0),
        value: items.reduce((s, p) => s + p.stock * p.price, 0),
        alerts: items.filter((p) => p.stock <= p.minStock).length
      };
    };
    const foodStats = summarizeLine("alimentos");
    const petStats = summarizeLine("mascotas");
    const foodShare = totalValue > 0 ? Math.round((foodStats.value / totalValue) * 100) : 0;
    const petShare = totalValue > 0 ? Math.max(0, 100 - foodShare) : 0;

    // Agrupar valor por categoría
    const byCat = state.categories.map((cat) => {
      const items = state.products.filter((p) => p.category === cat);
      const value = items.reduce((sum, p) => sum + p.stock * p.price, 0);
      const units = items.reduce((sum, p) => sum + p.stock, 0);
      const line = getCategoryLine(state, cat);
      return { cat, value, units, count: items.length, line };
    }).sort((a, b) => b.value - a.value);

    const maxCatValue = Math.max(...byCat.map((c) => c.value), 1);
    const recentMovs = state.movements.slice(0, 6);

    container.innerHTML = `
      <div class="kpi-grid">
        <article class="kpi-card">
          <div class="kpi-top">
            <span>Productos (SKU)</span>
            <span class="kpi-icon info" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/></svg>
            </span>
          </div>
          <div class="kpi-value">${numFmt.format(totalSkus)}</div>
          <div class="kpi-foot">${foodStats.skus} alimentos · ${petStats.skus} mascotas</div>
        </article>

        <article class="kpi-card">
          <div class="kpi-top">
            <span>Unidades en stock</span>
            <span class="kpi-icon ok" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 6 9 17l-5-5"/></svg>
            </span>
          </div>
          <div class="kpi-value">${numFmt.format(totalUnits)}</div>
          <div class="kpi-foot">${totalSkus - outProducts.length} productos disponibles</div>
        </article>

        <article class="kpi-card">
          <div class="kpi-top">
            <span>Valor del inventario</span>
            <span class="kpi-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="2" x2="12" y2="22"/><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/></svg>
            </span>
          </div>
          <div class="kpi-value">${formatMoney(totalValue)}</div>
          <div class="kpi-foot">Calculado a precio unitario actual</div>
        </article>

        <article class="kpi-card">
          <div class="kpi-top">
            <span>Alertas de reposición</span>
            <span class="kpi-icon warn" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
            </span>
          </div>
          <div class="kpi-value">${lowProducts.length + outProducts.length}</div>
          <div class="kpi-foot">${outProducts.length} agotados · ${lowProducts.length} en stock bajo</div>
        </article>
      </div>

      <div class="line-split-grid">
        <article class="line-card alimentos">
          <div class="line-card-head">
            <div class="line-card-title">
              <span class="line-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z" />
                  <path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12" />
                </svg>
              </span>
              <div>
                <h3>Alimentos</h3>
                <span class="line-card-sub">${foodShare}% del valor total · ${foodStats.alerts} alerta(s)</span>
              </div>
            </div>
            <button class="link-btn" data-go-line="alimentos" type="button">Explorar →</button>
          </div>
          <div class="line-share-track">
            <div class="line-share-fill" style="width:${foodShare}%"></div>
          </div>
          <div class="line-card-stats">
            <div class="line-stat"><div class="label">SKUs</div><div class="val">${foodStats.skus}</div></div>
            <div class="line-stat"><div class="label">Unidades</div><div class="val">${numFmt.format(foodStats.units)}</div></div>
            <div class="line-stat"><div class="label">Valor</div><div class="val">${formatMoney(foodStats.value)}</div></div>
          </div>
        </article>

        <article class="line-card mascotas">
          <div class="line-card-head">
            <div class="line-card-title">
              <span class="line-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <circle cx="11" cy="4" r="2" />
                  <circle cx="18" cy="8" r="2" />
                  <circle cx="20" cy="16" r="2" />
                  <path d="M9 10a5 5 0 0 1 5 5v3.5a3.5 3.5 0 0 1-6.84 1.045Q6.52 17.48 4.46 16.84A3.5 3.5 0 0 1 5.5 10Z" />
                </svg>
              </span>
              <div>
                <h3>Mascotas</h3>
                <span class="line-card-sub">${petShare}% del valor total · ${petStats.alerts} alerta(s)</span>
              </div>
            </div>
            <button class="link-btn" data-go-line="mascotas" type="button">Explorar →</button>
          </div>
          <div class="line-share-track">
            <div class="line-share-fill" style="width:${petShare}%"></div>
          </div>
          <div class="line-card-stats">
            <div class="line-stat"><div class="label">SKUs</div><div class="val">${petStats.skus}</div></div>
            <div class="line-stat"><div class="label">Unidades</div><div class="val">${numFmt.format(petStats.units)}</div></div>
            <div class="line-stat"><div class="label">Valor</div><div class="val">${formatMoney(petStats.value)}</div></div>
          </div>
        </article>
      </div>

      <div class="dashboard-grid">
        <article class="panel">
          <div class="panel-header">
            <h2 class="panel-title">Valor del inventario por categoría</h2>
            <button class="link-btn" data-go-view="categories" type="button">Ver categorías</button>
          </div>
          <div class="panel-body">
            ${byCat.length === 0 ? `<p class="muted-note">Sin categorías registradas.</p>` : `
              <div class="cat-chart">
                ${byCat.map((item) => `
                  <div class="cat-bar-row">
                    <span class="cat-bar-label" title="${escapeHtml(item.cat)}">${escapeHtml(item.cat)}</span>
                    <div class="cat-bar-track">
                      <div class="cat-bar-fill ${item.line}" style="width:${Math.max(item.value > 0 ? 4 : 0, Math.round((item.value / maxCatValue) * 100))}%"></div>
                    </div>
                    <span class="cat-bar-val">${formatMoney(item.value)}</span>
                  </div>
                `).join("")}
              </div>
            `}
          </div>
        </article>

        <article class="panel">
          <div class="panel-header">
            <h2 class="panel-title">Alertas de reposición</h2>
            <button class="link-btn" data-filter-status="alerts" type="button">Revisar todo</button>
          </div>
          ${alertProducts.length === 0 ? `
            <div class="empty-state">
              <h3>Todo en orden</h3>
              <p>No hay productos agotados ni por debajo del mínimo.</p>
            </div>
          ` : `
            <div class="alert-list">
              ${alertProducts.map((p) => {
                const st = getStockStatus(p);
                return `
                  <div class="alert-item">
                    <div class="alert-info">
                      <div class="alert-name">${escapeHtml(p.name)}</div>
                      <div class="alert-meta">${escapeHtml(p.sku)} · ${p.stock} / mín. ${p.minStock} ${escapeHtml(p.unit)}</div>
                    </div>
                    <div style="display:flex;align-items:center;gap:8px;flex-shrink:0;">
                      <span class="status-pill ${st.key}">${st.label}</span>
                      <button class="btn btn-secondary btn-sm" data-restock="${escapeHtml(p.id)}" type="button">Reponer</button>
                    </div>
                  </div>
                `;
              }).join("")}
            </div>
          `}
        </article>
      </div>

      <article class="panel dashboard-sales-panel">
        <div class="panel-header">
          <h2 class="panel-title">Empresas clientes, entregas y facturación</h2>
          <button class="link-btn" data-go-view="sales" type="button">Ver todo</button>
        </div>
        ${(state.sales || []).length === 0 ? `
          <div class="empty-state">
            <h3>Sin ventas registradas</h3>
            <p>Agrega tus ventas a empresas desde la sección Ventas y facturas.</p>
          </div>
        ` : `
          <div class="table-wrap">
            <table class="data-table mini-sale-table">
              <thead>
                <tr>
                  <th>Factura</th>
                  <th>Empresa cliente</th>
                  <th>Producto</th>
                  <th>Fecha entrega</th>
                  <th>Facturación</th>
                  <th class="num-col">Total</th>
                </tr>
              </thead>
              <tbody>
                ${(state.sales || [])
                  .slice()
                  .sort((a, b) => (a.deliveryDate || "").localeCompare(b.deliveryDate || ""))
                  .slice(0, 5)
                  .map((s) => {
                    const del = getEffectiveDeliveryStatus(s);
                    const bilLabel = BILLING_LABELS[s.billingStatus] || s.billingStatus;
                    return `
                      <tr>
                        <td><span class="sku-tag">${escapeHtml(s.invoiceNumber)}</span></td>
                        <td><strong>${escapeHtml(s.company)}</strong></td>
                        <td>
                          <div class="prod-cell">
                            <span class="prod-name">${escapeHtml(s.productName)}</span>
                            <span class="prod-sub">${s.qty} ${escapeHtml(s.unit || "und")} · ${escapeHtml(s.sku)}</span>
                          </div>
                        </td>
                        <td>
                          <div class="delivery-cell">
                            <span class="delivery-date-text">${formatShortDate(s.deliveryDate)}</span>
                            <span class="status-pill ${del.key}">${del.label}</span>
                          </div>
                        </td>
                        <td><span class="status-pill ${escapeHtml(s.billingStatus)}">${bilLabel}</span></td>
                        <td class="num-col"><strong>${formatMoney(s.total)}</strong></td>
                      </tr>
                    `;
                  }).join("")}
              </tbody>
            </table>
          </div>
        `}
      </article>

      <article class="panel">
        <div class="panel-header">
          <h2 class="panel-title">Movimientos recientes</h2>
          <button class="link-btn" data-go-view="movements" type="button">Ver historial</button>
        </div>
        ${recentMovs.length === 0 ? `
          <div class="empty-state">
            <h3>Aún sin movimientos</h3>
            <p>Las entradas, salidas y ajustes aparecerán aquí.</p>
          </div>
        ` : `
          <div class="activity-list">
            ${recentMovs.map((m) => {
              const symbol = m.type === "in" ? "+" : m.type === "out" ? "−" : "=";
              const deltaText = m.type === "in" ? `+${m.qty}` : m.type === "out" ? `-${m.qty}` : `→ ${m.newStock}`;
              return `
                <div class="activity-item">
                  <span class="activity-dot ${m.type}">${symbol}</span>
                  <div class="alert-info">
                    <div class="alert-name">${escapeHtml(m.productName)}</div>
                    <div class="alert-meta">${escapeHtml(m.note)} · ${formatDateTime(m.date)}</div>
                  </div>
                  <span class="activity-delta ${m.type}">${deltaText}</span>
                </div>
              `;
            }).join("")}
          </div>
        `}
      </article>
    `;
  }

  // Renderizado: Inventario
  function getFilteredProducts() {
    const q = filters.invSearch.trim().toLowerCase();
    const list = state.products.filter((p) => {
      if (filters.invLine && getCategoryLine(state, p.category) !== filters.invLine) return false;
      if (q) {
        const hay = `${p.name} ${p.sku} ${p.category} ${p.supplier || ""} ${p.location || ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      if (filters.invCategory && p.category !== filters.invCategory) return false;
      if (filters.invStatus === "alerts") {
        if (p.stock > p.minStock) return false;
      } else if (filters.invStatus && getStockStatus(p).key !== filters.invStatus) {
        return false;
      }
      return true;
    });

    list.sort((a, b) => {
      switch (filters.invSort) {
        case "stock-asc":
          return a.stock - b.stock;
        case "stock-desc":
          return b.stock - a.stock;
        case "value-desc":
          return b.stock * b.price - a.stock * a.price;
        case "price-desc":
          return b.price - a.price;
        case "name-asc":
        default:
          return a.name.localeCompare(b.name, "es");
      }
    });

    return list;
  }

  function syncLinePills() {
    document.querySelectorAll(".line-pill").forEach((pill) => {
      pill.classList.toggle("active", pill.dataset.lineFilter === filters.invLine);
    });
  }

  function renderInventory() {
    syncLinePills();
    const list = getFilteredProducts();
    const hasFilters = Boolean(filters.invLine || filters.invSearch || filters.invCategory || filters.invStatus);
    $("invResultsCount").textContent = `${list.length} ${list.length === 1 ? "producto" : "productos"} de ${state.products.length}`;
    $("clearFiltersBtn").hidden = !hasFilters;

    const container = $("inventoryContainer");

    if (list.length === 0) {
      container.innerHTML = `
        <div class="panel empty-state">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
          <h3>No se encontraron productos</h3>
          <p>Prueba cambiando los filtros o agrega un nuevo producto al inventario.</p>
        </div>
      `;
      return;
    }

    if (inventoryLayout === "grid") {
      container.innerHTML = `
        <div class="product-grid">
          ${list.map((p) => {
            const st = getStockStatus(p);
            const pct = getStockPercent(p);
            return `
              <article class="product-card">
                <div class="card-head">
                  <div>
                    <span class="sku-tag">${escapeHtml(p.sku)}</span>
                    <h3 class="card-title">${escapeHtml(p.name)}</h3>
                    <span class="prod-sub">${escapeHtml(p.location || "Sin ubicación")}</span>
                  </div>
                  <span class="status-pill ${st.key}">${st.label}</span>
                </div>

                <div>
                  <span class="cat-chip ${getCategoryLine(state, p.category)}">${escapeHtml(p.category)}</span>
                </div>

                <div class="stock-cell">
                  <div class="stock-nums">
                    <strong>${p.stock} ${escapeHtml(p.unit)}</strong>
                    <span class="prod-sub">Mín. ${p.minStock}</span>
                  </div>
                  <div class="stock-bar ${st.key}">
                    <span style="width:${pct}%"></span>
                  </div>
                </div>

                <div class="card-stats">
                  <div>
                    <div class="card-stat-label">Precio unit.</div>
                    <div class="card-stat-val">${formatMoney(p.price)}</div>
                  </div>
                  <div>
                    <div class="card-stat-label">Valor total</div>
                    <div class="card-stat-val">${formatMoney(p.stock * p.price)}</div>
                  </div>
                </div>

                <div class="card-footer">
                  <div style="display:flex;gap:6px;">
                    <button class="qty-btn" data-qty-minus="${escapeHtml(p.id)}" type="button" title="Restar 1" aria-label="Restar 1">−</button>
                    <button class="qty-btn" data-qty-plus="${escapeHtml(p.id)}" type="button" title="Sumar 1" aria-label="Sumar 1">+</button>
                  </div>
                  <div class="row-actions">
                    <button class="icon-btn" data-edit="${escapeHtml(p.id)}" type="button" title="Editar" aria-label="Editar">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>
                    </button>
                    <button class="icon-btn danger" data-delete="${escapeHtml(p.id)}" type="button" title="Eliminar" aria-label="Eliminar">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/></svg>
                    </button>
                  </div>
                </div>
              </article>
            `;
          }).join("")}
        </div>
      `;
      return;
    }

    container.innerHTML = `
      <div class="panel table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>SKU</th>
              <th>Producto</th>
              <th>Categoría</th>
              <th>Stock</th>
              <th class="num-col">Precio unit.</th>
              <th class="num-col">Valor total</th>
              <th>Estado</th>
              <th class="num-col">Acciones</th>
            </tr>
          </thead>
          <tbody>
            ${list.map((p) => {
              const st = getStockStatus(p);
              const pct = getStockPercent(p);
              return `
                <tr>
                  <td><span class="sku-tag">${escapeHtml(p.sku)}</span></td>
                  <td>
                    <div class="prod-cell">
                      <span class="prod-name">${escapeHtml(p.name)}</span>
                      <span class="prod-sub">${escapeHtml(p.supplier || "Sin proveedor")}${p.location ? ` · ${escapeHtml(p.location)}` : ""}</span>
                    </div>
                  </td>
                  <td><span class="cat-chip ${getCategoryLine(state, p.category)}">${escapeHtml(p.category)}</span></td>
                  <td>
                    <div class="stock-cell">
                      <div class="stock-nums">
                        <strong>${p.stock} ${escapeHtml(p.unit)}</strong>
                        <span class="prod-sub">mín. ${p.minStock}</span>
                      </div>
                      <div class="stock-bar ${st.key}">
                        <span style="width:${pct}%"></span>
                      </div>
                    </div>
                  </td>
                  <td class="num-col">${formatMoney(p.price)}</td>
                  <td class="num-col"><strong>${formatMoney(p.stock * p.price)}</strong></td>
                  <td><span class="status-pill ${st.key}">${st.label}</span></td>
                  <td>
                    <div class="row-actions">
                      <button class="qty-btn" data-qty-minus="${escapeHtml(p.id)}" type="button" title="Salida rápida (-1)" aria-label="Salida rápida">−</button>
                      <button class="qty-btn" data-qty-plus="${escapeHtml(p.id)}" type="button" title="Entrada rápida (+1)" aria-label="Entrada rápida">+</button>
                      <button class="icon-btn" data-move="${escapeHtml(p.id)}" type="button" title="Registrar movimiento" aria-label="Registrar movimiento">
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="m17 2 4 4-4 4"/><path d="M3 11v-1a4 4 0 0 1 4-4h14"/><path d="m7 22-4-4 4-4"/><path d="M21 13v1a4 4 0 0 1-4 4H3"/></svg>
                      </button>
                      <button class="icon-btn" data-edit="${escapeHtml(p.id)}" type="button" title="Editar" aria-label="Editar">
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>
                      </button>
                      <button class="icon-btn danger" data-delete="${escapeHtml(p.id)}" type="button" title="Eliminar" aria-label="Eliminar">
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/></svg>
                      </button>
                    </div>
                  </td>
                </tr>
              `;
            }).join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  // Renderizado: Movimientos
  function renderMovements() {
    const q = filters.movSearch.trim().toLowerCase();
    const list = state.movements.filter((m) => {
      if (filters.movType && m.type !== filters.movType) return false;
      if (q) {
        const hay = `${m.productName} ${m.sku} ${m.note}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const container = $("movementsContainer");
    if (list.length === 0) {
      container.innerHTML = `
        <div class="panel empty-state">
          <h3>Sin movimientos para mostrar</h3>
          <p>Registra una entrada, salida o ajuste para empezar a llevar el historial.</p>
        </div>
      `;
      return;
    }

    const typeLabel = { in: "Entrada", out: "Salida", adjust: "Ajuste" };

    container.innerHTML = `
      <div class="panel table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Fecha</th>
              <th>Producto</th>
              <th>Tipo</th>
              <th class="num-col">Anterior</th>
              <th class="num-col">Cambio</th>
              <th class="num-col">Resultante</th>
              <th>Motivo / Nota</th>
            </tr>
          </thead>
          <tbody>
            ${list.map((m) => {
              const change = m.type === "in" ? `+${m.qty}` : m.type === "out" ? `-${m.qty}` : `${m.newStock - m.previousStock >= 0 ? "+" : ""}${m.newStock - m.previousStock}`;
              const pillClass = m.type === "in" ? "in" : m.type === "out" ? "out" : "adjust";
              return `
                <tr>
                  <td style="white-space:nowrap;color:var(--text-muted);">${formatDateTime(m.date)}</td>
                  <td>
                    <div class="prod-cell">
                      <span class="prod-name">${escapeHtml(m.productName)}</span>
                      <span class="prod-sub">${escapeHtml(m.sku)}</span>
                    </div>
                  </td>
                  <td><span class="status-pill ${pillClass}">${typeLabel[m.type]}</span></td>
                  <td class="num-col">${m.previousStock}</td>
                  <td class="num-col"><span class="activity-delta ${m.type}">${change}</span></td>
                  <td class="num-col"><strong>${m.newStock}</strong></td>
                  <td>${escapeHtml(m.note)}</td>
                </tr>
              `;
            }).join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  // Renderizado: Categorías
  function renderCategories() {
    const container = $("categoriesContainer");
    if (state.categories.length === 0) {
      container.innerHTML = `
        <div class="panel empty-state">
          <h3>No hay categorías</h3>
          <p>Crea una categoría arriba para clasificar tus productos.</p>
        </div>
      `;
      return;
    }

    container.innerHTML = `
      <div class="categories-grid">
        ${state.categories.map((cat) => {
          const items = state.products.filter((p) => p.category === cat);
          const units = items.reduce((s, p) => s + p.stock, 0);
          const value = items.reduce((s, p) => s + p.stock * p.price, 0);
          const alerts = items.filter((p) => p.stock <= p.minStock).length;
          const line = getCategoryLine(state, cat);
          const lineLabel = line === "mascotas" ? "Mascotas" : "Alimentos";
          return `
            <article class="category-card">
              <div class="category-card-top">
                <div>
                  <span class="line-badge ${line}">${lineLabel}</span>
                  <h3 class="category-name" style="margin-top:6px;">${escapeHtml(cat)}</h3>
                </div>
                ${alerts > 0 ? `<span class="status-pill low">${alerts} ${alerts === 1 ? "alerta" : "alertas"}</span>` : `<span class="status-pill ok">Óptimo</span>`}
              </div>

              <div class="category-metrics">
                <div class="metric-box">
                  <div class="label">SKUs</div>
                  <div class="val">${items.length}</div>
                </div>
                <div class="metric-box">
                  <div class="label">Unidades</div>
                  <div class="val">${numFmt.format(units)}</div>
                </div>
                <div class="metric-box">
                  <div class="label">Valor</div>
                  <div class="val">${formatMoney(value)}</div>
                </div>
              </div>

              <div style="display:flex;justify-content:space-between;align-items:center;">
                <button class="link-btn" data-open-cat="${escapeHtml(cat)}" type="button">Ver productos →</button>
                <button class="icon-btn danger" data-del-cat="${escapeHtml(cat)}" type="button" title="Eliminar categoría" aria-label="Eliminar categoría">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/></svg>
                </button>
              </div>
            </article>
          `;
        }).join("")}
      </div>
    `;
  }

  // Renderizado: Ventas y Facturación a Empresas
  function getFilteredSales() {
    const q = filters.salesSearch.trim().toLowerCase();
    const list = (state.sales || []).filter((s) => {
      if (q) {
        const hay = `${s.company} ${s.productName} ${s.sku} ${s.invoiceNumber} ${s.notes || ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      if (filters.salesBilling && s.billingStatus !== filters.salesBilling) return false;
      if (filters.salesDelivery && getEffectiveDeliveryStatus(s).key !== filters.salesDelivery) return false;
      return true;
    });

    list.sort((a, b) => {
      switch (filters.salesSort) {
        case "date-desc":
          return (b.deliveryDate || "").localeCompare(a.deliveryDate || "");
        case "total-desc":
          return Number(b.total) - Number(a.total);
        case "company-asc":
          return a.company.localeCompare(b.company, "es");
        case "date-asc":
        default:
          return (a.deliveryDate || "").localeCompare(b.deliveryDate || "");
      }
    });

    return list;
  }

  function renderSales() {
    const allSales = state.sales || [];
    const totalBilled = allSales.reduce((s, x) => s + Number(x.total || 0), 0);
    const paidSales = allSales.filter((x) => x.billingStatus === "pagada");
    const paidAmount = paidSales.reduce((s, x) => s + Number(x.total || 0), 0);
    const pendingSales = allSales.filter((x) => x.billingStatus !== "pagada");
    const pendingAmount = pendingSales.reduce((s, x) => s + Number(x.total || 0), 0);
    const pendingDeliveries = allSales.filter((x) => x.deliveryStatus !== "entregada");
    const lateCount = pendingDeliveries.filter((x) => getEffectiveDeliveryStatus(x).key === "atrasada").length;

    $("salesSummary").innerHTML = `
      <div class="kpi-grid">
        <article class="kpi-card">
          <div class="kpi-top">
            <span>Total facturado</span>
            <span class="kpi-icon info" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 2v20l2-1 2 1 2-1 2 1 2-1 2 1 2-1 2 1V2l-2 1-2-1-2 1-2-1-2 1-2-1-2 1Z"/></svg>
            </span>
          </div>
          <div class="kpi-value">${formatMoney(totalBilled)}</div>
          <div class="kpi-foot">${allSales.length} factura(s) · ${new Set(allSales.map((x) => x.company)).size} empresa(s)</div>
        </article>

        <article class="kpi-card">
          <div class="kpi-top">
            <span>Cobrado (Pagadas)</span>
            <span class="kpi-icon ok" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 6 9 17l-5-5"/></svg>
            </span>
          </div>
          <div class="kpi-value">${formatMoney(paidAmount)}</div>
          <div class="kpi-foot">${paidSales.length} factura(s) pagada(s)</div>
        </article>

        <article class="kpi-card">
          <div class="kpi-top">
            <span>Por cobrar</span>
            <span class="kpi-icon warn" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>
            </span>
          </div>
          <div class="kpi-value">${formatMoney(pendingAmount)}</div>
          <div class="kpi-foot">${pendingSales.length} pendiente(s) / emitida(s)</div>
        </article>

        <article class="kpi-card">
          <div class="kpi-top">
            <span>Entregas pendientes</span>
            <span class="kpi-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="1" y="3" width="15" height="13"/><polygon points="16 8 20 8 23 11 23 16 16 16 16 8"/><circle cx="5.5" cy="18.5" r="2.5"/><circle cx="18.5" cy="18.5" r="2.5"/></svg>
            </span>
          </div>
          <div class="kpi-value">${pendingDeliveries.length}</div>
          <div class="kpi-foot">${lateCount > 0 ? `${lateCount} atrasada(s)` : "Todas dentro de fecha"}</div>
        </article>
      </div>
    `;

    const list = getFilteredSales();
    const hasFilters = Boolean(filters.salesSearch || filters.salesBilling || filters.salesDelivery);
    $("salesResultsCount").textContent = `${list.length} ${list.length === 1 ? "registro" : "registros"} de ${allSales.length}`;
    $("clearSalesFiltersBtn").hidden = !hasFilters;

    const container = $("salesContainer");
    if (list.length === 0) {
      container.innerHTML = `
        <div class="panel empty-state">
          <h3>Sin ventas para mostrar</h3>
          <p>Ajusta los filtros o registra una nueva venta a empresa cliente.</p>
        </div>
      `;
      return;
    }

    container.innerHTML = `
      <div class="panel table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Factura</th>
              <th>Empresa cliente</th>
              <th>Producto</th>
              <th class="num-col">Cant.</th>
              <th>Fecha entrega</th>
              <th>Facturación</th>
              <th class="num-col">Total</th>
              <th class="num-col">Acciones</th>
            </tr>
          </thead>
          <tbody>
            ${list.map((s) => {
              const del = getEffectiveDeliveryStatus(s);
              const bilLabel = BILLING_LABELS[s.billingStatus] || s.billingStatus;
              return `
                <tr>
                  <td><span class="sku-tag">${escapeHtml(s.invoiceNumber)}</span></td>
                  <td>
                    <div class="prod-cell">
                      <span class="prod-name">${escapeHtml(s.company)}</span>
                      <span class="prod-sub">${escapeHtml(s.notes || "Sin observaciones")}</span>
                    </div>
                  </td>
                  <td>
                    <div class="prod-cell">
                      <span class="prod-name">${escapeHtml(s.productName)}</span>
                      <span class="prod-sub">${escapeHtml(s.sku)} · ${formatMoney(s.unitPrice)} c/u</span>
                    </div>
                  </td>
                  <td class="num-col" style="white-space:nowrap;"><strong>${s.qty}</strong> ${escapeHtml(s.unit || "und")}</td>
                  <td>
                    <div class="delivery-cell">
                      <span class="delivery-date-text">${formatShortDate(s.deliveryDate)}</span>
                      <span class="status-pill ${del.key}">${del.label}</span>
                    </div>
                  </td>
                  <td><span class="status-pill ${escapeHtml(s.billingStatus)}">${bilLabel}</span></td>
                  <td class="num-col"><strong>${formatMoney(s.total)}</strong></td>
                  <td>
                    <div class="row-actions">
                      <button class="icon-btn ok" data-sale-toggle-delivery="${escapeHtml(s.id)}" type="button" title="${s.deliveryStatus === "entregada" ? "Marcar como programada" : "Marcar como entregada"}" aria-label="Cambiar estado de entrega">
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="1" y="3" width="15" height="13"/><polygon points="16 8 20 8 23 11 23 16 16 16 16 8"/><circle cx="5.5" cy="18.5" r="2.5"/><circle cx="18.5" cy="18.5" r="2.5"/></svg>
                      </button>
                      ${s.billingStatus !== "pagada" ? `
                        <button class="icon-btn ok" data-sale-mark-paid="${escapeHtml(s.id)}" type="button" title="Marcar factura como pagada" aria-label="Marcar factura como pagada">
                          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1"><path d="M20 6 9 17l-5-5"/></svg>
                        </button>
                      ` : ""}
                      <button class="icon-btn" data-sale-edit="${escapeHtml(s.id)}" type="button" title="Editar venta" aria-label="Editar venta">
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>
                      </button>
                      <button class="icon-btn danger" data-sale-delete="${escapeHtml(s.id)}" type="button" title="Eliminar venta" aria-label="Eliminar venta">
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/></svg>
                      </button>
                    </div>
                  </td>
                </tr>
              `;
            }).join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  function renderAll() {
    syncCategorySelects();
    syncAlertBadge();
    renderDashboard();
    renderInventory();
    renderSales();
    renderMovements();
    renderCategories();
  }

  // Enlace de eventos
  function bindEvents() {
    // Navegación sidebar
    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.view));
    });

    $("mobileMenuBtn").addEventListener("click", openMobileSidebar);
    $("sidebarBackdrop").addEventListener("click", closeMobileSidebar);
    $("themeToggleBtn").addEventListener("click", toggleTheme);

    // Botones principales topbar
    $("newProductBtn").addEventListener("click", () => openProductModal(null));
    $("quickMovementBtn").addEventListener("click", () => openMovementModal(null, "in"));
    $("newMovementViewBtn").addEventListener("click", () => openMovementModal(null, "in"));
    $("exportCsvBtn").addEventListener("click", exportCsv);

    $("resetDemoBtn").addEventListener("click", () => {
      askConfirm(
        "Restaurar datos de ejemplo",
        "Se reemplazarán los productos, categorías y movimientos actuales por el catálogo inicial de demostración.",
        () => {
          state = createInitialState();
          filters.invLine = "";
          filters.invSearch = "";
          filters.invCategory = "";
          filters.invStatus = "";
          filters.salesSearch = "";
          filters.salesBilling = "";
          filters.salesDelivery = "";
          filters.movSearch = "";
          filters.movType = "";
          $("invSearchInput").value = "";
          $("globalSearchInput").value = "";
          $("salesSearchInput").value = "";
          $("movSearchInput").value = "";
          persistAndRender();
          showToast("Datos de ejemplo restaurados");
        },
        "Restaurar"
      );
    });

    // Búsqueda global sincronizada con inventario
    $("globalSearchInput").addEventListener("input", (e) => {
      filters.invSearch = e.target.value;
      $("invSearchInput").value = e.target.value;
      if (currentView !== "inventory") switchView("inventory");
      else renderInventory();
    });

    // Filtros de inventario
    $("invSearchInput").addEventListener("input", (e) => {
      filters.invSearch = e.target.value;
      $("globalSearchInput").value = e.target.value;
      renderInventory();
    });

    $("invCategoryFilter").addEventListener("change", (e) => {
      filters.invCategory = e.target.value;
      renderInventory();
    });

    $("invStatusFilter").addEventListener("change", (e) => {
      filters.invStatus = e.target.value;
      renderInventory();
    });

    $("invSortSelect").addEventListener("change", (e) => {
      filters.invSort = e.target.value;
      renderInventory();
    });

    // Filtros de línea (Todo / Alimentos / Mascotas)
    document.querySelectorAll(".line-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        filters.invLine = pill.dataset.lineFilter;
        renderInventory();
      });
    });

    $("clearFiltersBtn").addEventListener("click", () => {
      filters.invLine = "";
      filters.invSearch = "";
      filters.invCategory = "";
      filters.invStatus = "";
      $("invSearchInput").value = "";
      $("globalSearchInput").value = "";
      $("invCategoryFilter").value = "";
      $("invStatusFilter").value = "";
      renderInventory();
    });

    // Toggle tabla / tarjetas
    document.querySelectorAll(".seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        inventoryLayout = btn.dataset.layout;
        document.querySelectorAll(".seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
        renderInventory();
      });
    });

    // Filtros y acciones de ventas a empresas
    $("newSaleBtn").addEventListener("click", () => openSaleModal(null));
    $("exportSalesCsvBtn").addEventListener("click", exportSalesCsv);

    $("salesSearchInput").addEventListener("input", (e) => {
      filters.salesSearch = e.target.value;
      renderSales();
    });

    $("salesBillingFilter").addEventListener("change", (e) => {
      filters.salesBilling = e.target.value;
      renderSales();
    });

    $("salesDeliveryFilter").addEventListener("change", (e) => {
      filters.salesDelivery = e.target.value;
      renderSales();
    });

    $("salesSortSelect").addEventListener("change", (e) => {
      filters.salesSort = e.target.value;
      renderSales();
    });

    $("clearSalesFiltersBtn").addEventListener("click", () => {
      filters.salesSearch = "";
      filters.salesBilling = "";
      filters.salesDelivery = "";
      $("salesSearchInput").value = "";
      $("salesBillingFilter").value = "";
      $("salesDeliveryFilter").value = "";
      renderSales();
    });

    $("saleProduct").addEventListener("change", () => {
      const prod = state.products.find((p) => p.id === $("saleProduct").value);
      if (prod && !$("saleId").value) {
        $("salePrice").value = prod.price.toFixed(2);
      }
      updateSalePreview();
    });
    $("saleQty").addEventListener("input", updateSalePreview);
    $("salePrice").addEventListener("input", updateSalePreview);
    $("saleDeductStock").addEventListener("change", updateSalePreview);

    $("saleForm").addEventListener("submit", (e) => {
      e.preventDefault();
      state.sales = state.sales || [];
      const id = $("saleId").value;
      const company = $("saleCompany").value.trim();
      const invoiceNumber = $("saleInvoice").value.trim().toUpperCase();
      const deliveryDate = $("saleDeliveryDate").value;
      const productId = $("saleProduct").value;
      const qty = Math.max(1, Math.floor(Number($("saleQty").value)));
      const unitPrice = Math.max(0, Number($("salePrice").value));
      const total = Number((qty * unitPrice).toFixed(2));
      const deliveryStatus = $("saleDeliveryStatus").value;
      const billingStatus = $("saleBillingStatus").value;
      const notes = $("saleNotes").value.trim();
      const prod = state.products.find((p) => p.id === productId);

      if (id) {
        const target = state.sales.find((s) => s.id === id);
        if (!target) return;
        Object.assign(target, {
          company,
          invoiceNumber,
          deliveryDate,
          productId,
          productName: prod ? prod.name : target.productName,
          sku: prod ? prod.sku : target.sku,
          unit: prod ? prod.unit : target.unit,
          qty,
          unitPrice,
          total,
          deliveryStatus,
          billingStatus,
          notes
        });
        showToast("Venta y factura actualizadas");
      } else {
        if (!prod) {
          showToast("Selecciona un producto válido.", "error");
          return;
        }
        const deduct = $("saleDeductStock").checked;
        if (deduct) {
          const ok = applyStockMovement(
            prod.id,
            "out",
            qty,
            `Venta ${invoiceNumber} · ${company}`
          );
          if (!ok) return;
        }
        state.sales.unshift({
          id: uid("s"),
          invoiceNumber,
          company,
          productId: prod.id,
          productName: prod.name,
          sku: prod.sku,
          unit: prod.unit,
          qty,
          unitPrice,
          total,
          deliveryDate,
          deliveryStatus,
          billingStatus,
          notes
        });
        showToast(`Venta ${invoiceNumber} registrada para ${company}`);
      }

      closeModal("saleModal");
      persistAndRender();
    });

    // Filtros movimientos
    $("movSearchInput").addEventListener("input", (e) => {
      filters.movSearch = e.target.value;
      renderMovements();
    });

    $("movTypeFilter").addEventListener("change", (e) => {
      filters.movType = e.target.value;
      renderMovements();
    });

    // Agregar categoría
    $("addCategoryForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const name = $("newCategoryInput").value.trim();
      const line = $("newCategoryLine").value === "mascotas" ? "mascotas" : "alimentos";
      if (!name) return;
      if (state.categories.some((c) => c.toLowerCase() === name.toLowerCase())) {
        showToast("Esa categoría ya existe.", "error");
        return;
      }
      state.categories.push(name);
      state.categoryLines = state.categoryLines || {};
      state.categoryLines[name] = line;
      $("newCategoryInput").value = "";
      persistAndRender();
      showToast(`Categoría "${name}" agregada`);
    });

    // Guardar producto
    $("productForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const id = $("prodId").value;
      const name = $("prodName").value.trim();
      const sku = $("prodSku").value.trim().toUpperCase();
      const category = $("prodCategory").value;
      const stock = Math.max(0, Math.floor(Number($("prodStock").value)));
      const minStock = Math.max(0, Math.floor(Number($("prodMinStock").value)));
      const price = Math.max(0, Number($("prodPrice").value));
      const unit = $("prodUnit").value;
      const supplier = $("prodSupplier").value.trim();
      const location = $("prodLocation").value.trim();

      const duplicate = state.products.find((p) => p.sku.toUpperCase() === sku && p.id !== id);
      if (duplicate) {
        showToast(`El SKU ${sku} ya pertenece a otro producto.`, "error");
        return;
      }

      if (id) {
        const target = state.products.find((p) => p.id === id);
        if (!target) return;
        const oldStock = target.stock;
        Object.assign(target, { name, sku, category, stock, minStock, price, unit, supplier, location });
        if (oldStock !== stock) {
          state.movements.unshift({
            id: uid("m"),
            productId: target.id,
            productName: name,
            sku,
            type: "adjust",
            qty: stock,
            previousStock: oldStock,
            newStock: stock,
            note: "Ajuste al editar producto",
            date: new Date().toISOString()
          });
        }
        showToast("Producto actualizado");
      } else {
        const newProduct = { id: uid("p"), name, sku, category, stock, minStock, price, unit, supplier, location };
        state.products.unshift(newProduct);
        if (stock > 0) {
          state.movements.unshift({
            id: uid("m"),
            productId: newProduct.id,
            productName: name,
            sku,
            type: "in",
            qty: stock,
            previousStock: 0,
            newStock: stock,
            note: "Stock inicial",
            date: new Date().toISOString()
          });
        }
        showToast(`Producto "${name}" agregado`);
      }

      closeModal("productModal");
      persistAndRender();
    });

    // Formulario de movimiento
    $("movProduct").addEventListener("change", updateMovementPreview);
    $("movType").addEventListener("change", updateMovementPreview);
    $("movQty").addEventListener("input", updateMovementPreview);

    $("movementForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const productId = $("movProduct").value;
      const type = $("movType").value;
      const qty = Math.floor(Number($("movQty").value));
      const note = $("movNote").value;

      if (applyStockMovement(productId, type, qty, note)) {
        closeModal("movementModal");
        persistAndRender();
        showToast("Movimiento registrado");
      }
    });

    // Confirmación genérica
    $("confirmModalBtn").addEventListener("click", () => {
      const fn = pendingConfirm;
      closeModal("confirmModal");
      if (typeof fn === "function") fn();
    });

    // Cierre de modales
    document.querySelectorAll("[data-close-modal]").forEach((btn) => {
      btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
    });

    document.querySelectorAll(".modal-overlay").forEach((overlay) => {
      overlay.addEventListener("click", (e) => {
        if (e.target === overlay) closeModal(overlay.id);
      });
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        ["productModal", "movementModal", "saleModal", "confirmModal"].forEach((id) => {
          if (!$(id).hidden) closeModal(id);
        });
      }
    });

    // Delegación de eventos en contenido dinámico
    document.querySelector(".content").addEventListener("click", (e) => {
      const goView = e.target.closest("[data-go-view]");
      if (goView) {
        switchView(goView.dataset.goView);
        return;
      }

      const goLine = e.target.closest("[data-go-line]");
      if (goLine) {
        filters.invLine = goLine.dataset.goLine;
        filters.invCategory = "";
        $("invCategoryFilter").value = "";
        switchView("inventory");
        return;
      }

      const filterStatus = e.target.closest("[data-filter-status]");
      if (filterStatus) {
        filters.invStatus = filterStatus.dataset.filterStatus;
        $("invStatusFilter").value = filters.invStatus;
        switchView("inventory");
        return;
      }

      const restock = e.target.closest("[data-restock]");
      if (restock) {
        openMovementModal(restock.dataset.restock, "in");
        return;
      }

      const qtyPlus = e.target.closest("[data-qty-plus]");
      if (qtyPlus) {
        quickAdjust(qtyPlus.dataset.qtyPlus, 1);
        return;
      }

      const qtyMinus = e.target.closest("[data-qty-minus]");
      if (qtyMinus) {
        quickAdjust(qtyMinus.dataset.qtyMinus, -1);
        return;
      }

      const moveBtn = e.target.closest("[data-move]");
      if (moveBtn) {
        openMovementModal(moveBtn.dataset.move, "in");
        return;
      }

      const editBtn = e.target.closest("[data-edit]");
      if (editBtn) {
        openProductModal(editBtn.dataset.edit);
        return;
      }

      const delBtn = e.target.closest("[data-delete]");
      if (delBtn) {
        const product = state.products.find((p) => p.id === delBtn.dataset.delete);
        if (!product) return;
        askConfirm(
          "Eliminar producto",
          `¿Seguro que deseas eliminar "${product.name}" (${product.sku})? Esta acción no se puede deshacer.`,
          () => {
            state.products = state.products.filter((p) => p.id !== product.id);
            persistAndRender();
            showToast("Producto eliminado");
          }
        );
        return;
      }

      const saleToggleDel = e.target.closest("[data-sale-toggle-delivery]");
      if (saleToggleDel) {
        const sale = (state.sales || []).find((s) => s.id === saleToggleDel.dataset.saleToggleDelivery);
        if (!sale) return;
        sale.deliveryStatus = sale.deliveryStatus === "entregada" ? "programada" : "entregada";
        persistAndRender();
        showToast(sale.deliveryStatus === "entregada" ? `Entrega confirmada (${sale.invoiceNumber})` : `Entrega marcada como programada`);
        return;
      }

      const salePaid = e.target.closest("[data-sale-mark-paid]");
      if (salePaid) {
        const sale = (state.sales || []).find((s) => s.id === salePaid.dataset.saleMarkPaid);
        if (!sale) return;
        sale.billingStatus = "pagada";
        persistAndRender();
        showToast(`Factura ${sale.invoiceNumber} marcada como pagada`);
        return;
      }

      const saleEdit = e.target.closest("[data-sale-edit]");
      if (saleEdit) {
        openSaleModal(saleEdit.dataset.saleEdit);
        return;
      }

      const saleDel = e.target.closest("[data-sale-delete]");
      if (saleDel) {
        const sale = (state.sales || []).find((s) => s.id === saleDel.dataset.saleDelete);
        if (!sale) return;
        askConfirm(
          "Eliminar venta / factura",
          `¿Seguro que deseas eliminar la factura ${sale.invoiceNumber} de "${sale.company}"?`,
          () => {
            state.sales = state.sales.filter((s) => s.id !== sale.id);
            persistAndRender();
            showToast("Venta eliminada");
          }
        );
        return;
      }

      const openCat = e.target.closest("[data-open-cat]");
      if (openCat) {
        filters.invLine = "";
        filters.invCategory = openCat.dataset.openCat;
        $("invCategoryFilter").value = filters.invCategory;
        switchView("inventory");
        return;
      }

      const delCat = e.target.closest("[data-del-cat]");
      if (delCat) {
        const cat = delCat.dataset.delCat;
        const usedCount = state.products.filter((p) => p.category === cat).length;
        if (usedCount > 0) {
          showToast(`No puedes eliminar "${cat}": tiene ${usedCount} producto(s) asignado(s).`, "error");
          return;
        }
        askConfirm(
          "Eliminar categoría",
          `¿Deseas eliminar la categoría "${cat}"?`,
          () => {
            state.categories = state.categories.filter((c) => c !== cat);
            if (state.categoryLines) delete state.categoryLines[cat];
            if (filters.invCategory === cat) filters.invCategory = "";
            persistAndRender();
            showToast("Categoría eliminada");
          }
        );
      }
    });
  }

  // Arranque
  initTheme();
  bindEvents();
  renderAll();
})();
