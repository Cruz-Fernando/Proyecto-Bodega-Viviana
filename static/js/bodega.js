// bodega v2.0 — transiciones fluidas, contadores KPI, alertas autocerrables, tema día/noche y filas dinámicas
(function () {
  "use strict";

  const reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Tema día / noche con View Transitions API si está disponible
  function aplicarTema(tema) {
    document.documentElement.setAttribute("data-tema", tema);
    try { localStorage.setItem("bodega-tema", tema); } catch (e) {}
    document.querySelectorAll("[data-set-tema]").forEach(function (btn) {
      btn.classList.toggle("active", btn.dataset.setTema === tema);
    });
  }

  function setTema(tema) {
    if (document.documentElement.getAttribute("data-tema") === tema) return;
    if (document.startViewTransition && !reducedMotion) {
      document.startViewTransition(function () { aplicarTema(tema); });
    } else {
      aplicarTema(tema);
    }
  }

  // Barra superior sutil de progreso al navegar o enviar formularios
  function activarBarraCarga() {
    const bar = document.getElementById("nav-progress");
    if (!bar) return;
    document.addEventListener("click", function (e) {
      const a = e.target.closest("a[href]");
      if (!a) return;
      const href = a.getAttribute("href");
      if (!href || href.startsWith("#") || href.startsWith("javascript:") || a.target === "_blank" || a.hasAttribute("download")) return;
      if (e.metaKey || e.ctrlKey || e.shiftKey) return;
      bar.classList.add("loading");
    });
    document.addEventListener("submit", function () {
      bar.classList.add("loading");
    });
    window.addEventListener("pageshow", function () {
      bar.classList.remove("loading");
    });
  }

  // Animación rápida para contadores numéricos en tarjetas KPI
  function animarKpis() {
    if (reducedMotion) return;
    document.querySelectorAll(".kpi-value").forEach(function (el) {
      const raw = el.textContent.trim();
      const match = raw.match(/^(\$?)([\d.,]+)$/);
      if (!match) return;
      const prefix = match[1];
      const numStr = match[2];
      // Determinar separador de miles (. en es-CO o , en en)
      const tieneComa = numStr.includes(",");
      const tienePunto = numStr.includes(".");
      let sep = "";
      let cleaned = numStr;
      if (tieneComa && !tienePunto) { sep = ","; cleaned = numStr.replace(/,/g, ""); }
      else if (tienePunto && !tieneComa) {
        const parts = numStr.split(".");
        if (parts.length > 2 || (parts.length === 2 && parts[1].length === 3)) {
          sep = ".";
          cleaned = numStr.replace(/\./g, "");
        }
      }
      const target = parseInt(cleaned, 10);
      if (!Number.isFinite(target) || target <= 0) return;

      const dur = 380;
      const start = performance.now();
      function tick(now) {
        const p = Math.min(1, (now - start) / dur);
        const eased = 1 - Math.pow(1 - p, 3);
        const val = Math.round(target * eased);
        const formatted = sep
          ? val.toString().replace(/\B(?=(\d{3})+(?!\d))/g, sep)
          : String(val);
        el.textContent = p < 1 ? prefix + formatted : raw;
        if (p < 1) requestAnimationFrame(tick);
      }
      requestAnimationFrame(tick);
    });
  }

  // Animación de barras de progreso (.line-bar > span, .stock-bar > span, .rank-fill)
  function animarBarras() {
    if (reducedMotion) return;
    document.querySelectorAll(".line-bar > span, .stock-bar > span, .rank-fill").forEach(function (span) {
      const target = span.style.width;
      if (!target || target === "0%") return;
      span.style.width = "0%";
      requestAnimationFrame(function () {
        requestAnimationFrame(function () {
          span.style.width = target;
        });
      });
    });
  }

  // Alertas Django con botón cerrar y auto-cierre suave
  function iniciarAlertas() {
    document.querySelectorAll(".messages .alert").forEach(function (alertEl) {
      if (alertEl.querySelector(".alert-close")) return;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "alert-close";
      btn.setAttribute("aria-label", "Cerrar aviso");
      btn.textContent = "×";
      function cerrar() {
        alertEl.style.opacity = "0";
        alertEl.style.transform = "translateX(12px)";
        setTimeout(function () { alertEl.remove(); }, 250);
      }
      btn.addEventListener("click", cerrar);
      alertEl.appendChild(btn);
      if (alertEl.classList.contains("success") || alertEl.classList.contains("info")) {
        setTimeout(cerrar, 4500);
      }
    });
  }

  // Mostrar / ocultar contraseña en login y formularios
  function iniciarToggleClave() {
    document.querySelectorAll("[data-toggle-password]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const input = document.getElementById(btn.dataset.togglePassword);
        if (!input) return;
        const mostrar = input.type === "password";
        input.type = mostrar ? "text" : "password";
        btn.setAttribute("aria-label", mostrar ? "Ocultar contraseña" : "Mostrar contraseña");
        btn.style.color = mostrar ? "var(--accent)" : "";
      });
    });
  }

  // Pantalla de carga inicial con zoom del logo (mínimo 1.55 s)
  function iniciarSplash() {
    const splash = document.getElementById("nb-splash");
    if (!splash || !document.documentElement.classList.contains("nb-splash-on")) return;
    const minMs = 1550;
    const inicio = performance.now();
    let oculto = false;

    function ocultar() {
      if (oculto) return;
      oculto = true;
      splash.classList.add("is-done");
      setTimeout(function () {
        document.documentElement.classList.remove("nb-splash-on");
        splash.remove();
      }, 450);
    }

    function intentar() {
      const restante = Math.max(0, minMs - (performance.now() - inicio));
      setTimeout(ocultar, restante);
    }

    if (document.readyState === "complete") {
      intentar();
    } else {
      window.addEventListener("load", intentar, { once: true });
    }
    // Failsafe para que nunca bloquee la pantalla
    setTimeout(ocultar, 2600);
  }

  document.addEventListener("DOMContentLoaded", function () {
    const actual = document.documentElement.getAttribute("data-tema") || "dia";
    document.querySelectorAll("[data-set-tema]").forEach(function (btn) {
      btn.classList.toggle("active", btn.dataset.setTema === actual);
      btn.addEventListener("click", function () { setTema(btn.dataset.setTema); });
    });

    iniciarSplash();
    activarBarraCarga();
    iniciarAlertas();
    iniciarToggleClave();
    animarKpis();
    animarBarras();

    // Menú lateral móvil
    const sidebar = document.getElementById("sidebar");
    const backdrop = document.getElementById("sidebar-backdrop");
    const openBtn = document.getElementById("mobile-menu-btn");
    if (openBtn && sidebar && backdrop) {
      openBtn.addEventListener("click", function () {
        sidebar.classList.toggle("open");
        backdrop.classList.toggle("open");
      });
      backdrop.addEventListener("click", function () {
        sidebar.classList.remove("open");
        backdrop.classList.remove("open");
      });
    }

    // Filas dinámicas de productos en "Agendar venta / entrega"
    const itemsList = document.getElementById("items-list");
    const addItemBtn = document.getElementById("add-item-btn");
    const tpl = document.getElementById("item-row-template");
    const totalEl = document.getElementById("items-grand-total");

    function formatCOP(val) {
      return "$" + (Number(val) || 0).toLocaleString("es-CO", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      });
    }

    function recalcItems() {
      if (!itemsList || !totalEl) return;
      let total = 0;
      itemsList.querySelectorAll(".item-row").forEach(function (row) {
        const qty = parseFloat(row.querySelector('[name="item_cantidad"]').value) || 0;
        const price = parseFloat(row.querySelector('[name="item_precio"]').value) || 0;
        const sub = qty * price;
        total += sub;
        const subEl = row.querySelector(".item-subtotal");
        if (subEl) subEl.textContent = formatCOP(sub);
      });
      totalEl.textContent = formatCOP(total);
    }

    function bindRow(row) {
      const select = row.querySelector('[name="item_producto"]');
      const priceInput = row.querySelector('[name="item_precio"]');
      const qtyInput = row.querySelector('[name="item_cantidad"]');
      const removeBtn = row.querySelector(".btn-remove-item");

      if (select && priceInput) {
        select.addEventListener("change", function () {
          const opt = select.options[select.selectedIndex];
          if (opt && opt.dataset.precio) priceInput.value = opt.dataset.precio;
          recalcItems();
        });
      }
      if (qtyInput) qtyInput.addEventListener("input", recalcItems);
      if (priceInput) priceInput.addEventListener("input", recalcItems);
      if (removeBtn) {
        removeBtn.addEventListener("click", function () {
          if (itemsList.querySelectorAll(".item-row").length > 1) {
            row.style.opacity = "0";
            row.style.transform = "translateY(-4px)";
            row.style.transition = "all 0.16s ease";
            setTimeout(function () { row.remove(); recalcItems(); }, 160);
          }
        });
      }
    }

    if (itemsList && addItemBtn && tpl) {
      function addRow() {
        const node = tpl.content.cloneNode(true);
        itemsList.appendChild(node);
        bindRow(itemsList.lastElementChild);
        recalcItems();
      }
      addItemBtn.addEventListener("click", addRow);
      addRow();
    }
  });
})();
