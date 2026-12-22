// Datos iniciales y persistencia en localStorage para bodega (Alimentos y Mascotas)

const STORAGE_KEY = "bodega_state_v2";
const THEME_KEY = "bodega_theme";

const DEFAULT_CATEGORY_LINES = {
  "Despensa y granos": "alimentos",
  "Lácteos y huevos": "alimentos",
  "Bebidas": "alimentos",
  "Snacks y panadería": "alimentos",
  "Alimento mascotas": "mascotas",
  "Higiene mascota": "mascotas",
  "Accesorios y premios": "mascotas"
};

const DEFAULT_CATEGORIES = Object.keys(DEFAULT_CATEGORY_LINES);

function hoursAgoIso(hours) {
  return new Date(Date.now() - hours * 3600 * 1000).toISOString();
}

function daysFromTodayYmd(offsetDays) {
  const d = new Date();
  d.setDate(d.getDate() + offsetDays);
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function createInitialSales() {
  return [
    {
      id: "s-1",
      invoiceNumber: "FAC-2026-001",
      company: "Clínica Veterinaria Huellas",
      productId: "p-11",
      productName: "Croquetas Perro Adulto Pollo 15 kg",
      sku: "MAS-001",
      qty: 4,
      unit: "bol",
      unitPrice: 34.50,
      total: 138.00,
      deliveryDate: daysFromTodayYmd(1),
      deliveryStatus: "programada",
      billingStatus: "emitida",
      notes: "Entrega por recepción lateral"
    },
    {
      id: "s-2",
      invoiceNumber: "FAC-2026-002",
      company: "MiniMarket El Parque",
      productId: "p-1",
      productName: "Arroz Extra Grano Largo 1 kg",
      sku: "ALI-001",
      qty: 20,
      unit: "kg",
      unitPrice: 1.55,
      total: 31.00,
      deliveryDate: daysFromTodayYmd(-2),
      deliveryStatus: "entregada",
      billingStatus: "pagada",
      notes: "Transferencia confirmada"
    },
    {
      id: "s-3",
      invoiceNumber: "FAC-2026-003",
      company: "Pet Shop Bigotes",
      productId: "p-12",
      productName: "Alimento Gato Salmón 3 kg",
      sku: "MAS-002",
      qty: 6,
      unit: "bol",
      unitPrice: 14.90,
      total: 89.40,
      deliveryDate: daysFromTodayYmd(-1),
      deliveryStatus: "programada",
      billingStatus: "pendiente",
      notes: "Confirmar horario antes de salir"
    },
    {
      id: "s-4",
      invoiceNumber: "FAC-2026-004",
      company: "Café Aroma Central",
      productId: "p-8",
      productName: "Café Tostado Molido 250 g",
      sku: "BEB-002",
      qty: 10,
      unit: "pq",
      unitPrice: 4.50,
      total: 45.00,
      deliveryDate: daysFromTodayYmd(2),
      deliveryStatus: "programada",
      billingStatus: "pagada",
      notes: "Pago anticipado con factura electrónica"
    },
    {
      id: "s-5",
      invoiceNumber: "FAC-2026-005",
      company: "Restaurante La Mesa Verde",
      productId: "p-3",
      productName: "Aceite de Oliva Extra Virgen 500 ml",
      sku: "ALI-003",
      qty: 5,
      unit: "bot",
      unitPrice: 6.40,
      total: 32.00,
      deliveryDate: daysFromTodayYmd(3),
      deliveryStatus: "programada",
      billingStatus: "pendiente",
      notes: "Solicita factura a crédito 15 días"
    },
    {
      id: "s-6",
      invoiceNumber: "FAC-2026-006",
      company: "Guardería Canina Patitas",
      productId: "p-16",
      productName: "Galletas Premio para Perro 300 g",
      sku: "ACC-001",
      qty: 8,
      unit: "pq",
      unitPrice: 3.75,
      total: 30.00,
      deliveryDate: daysFromTodayYmd(-4),
      deliveryStatus: "entregada",
      billingStatus: "pagada",
      notes: "Recibió encargado de turno"
    },
    {
      id: "s-7",
      invoiceNumber: "FAC-2026-007",
      company: "Hotel Pet Friendly Sol",
      productId: "p-13",
      productName: "Comida Húmeda Gato Atún 85 g",
      sku: "MAS-003",
      qty: 24,
      unit: "lat",
      unitPrice: 1.35,
      total: 32.40,
      deliveryDate: daysFromTodayYmd(5),
      deliveryStatus: "programada",
      billingStatus: "emitida",
      notes: "Enviar copia de factura por correo"
    }
  ];
}

function getCategoryLine(targetState, category) {
  if (targetState && targetState.categoryLines && targetState.categoryLines[category]) {
    return targetState.categoryLines[category];
  }
  const lower = String(category || "").toLowerCase();
  if (
    lower.includes("mascota") ||
    lower.includes("perro") ||
    lower.includes("gato") ||
    lower.includes("pet") ||
    lower.includes("arena") ||
    lower.includes("correa")
  ) {
    return "mascotas";
  }
  return "alimentos";
}

function createInitialState() {
  return {
    categories: [...DEFAULT_CATEGORIES],
    categoryLines: { ...DEFAULT_CATEGORY_LINES },
    products: [
      // Alimentos
      {
        id: "p-1",
        sku: "ALI-001",
        name: "Arroz Extra Grano Largo 1 kg",
        category: "Despensa y granos",
        stock: 52,
        minStock: 16,
        price: 1.55,
        unit: "kg",
        supplier: "Molinos del Sur",
        location: "Pasillo 1 · Granos"
      },
      {
        id: "p-2",
        sku: "ALI-002",
        name: "Lentejas Seleccionadas 500 g",
        category: "Despensa y granos",
        stock: 28,
        minStock: 10,
        price: 1.35,
        unit: "pq",
        supplier: "Molinos del Sur",
        location: "Pasillo 1 · Granos"
      },
      {
        id: "p-3",
        sku: "ALI-003",
        name: "Aceite de Oliva Extra Virgen 500 ml",
        category: "Despensa y granos",
        stock: 7,
        minStock: 10,
        price: 6.40,
        unit: "bot",
        supplier: "Alimentos del Valle",
        location: "Pasillo 1 · Est. 3"
      },
      {
        id: "p-4",
        sku: "LAC-001",
        name: "Leche Entera Fresca 1 L",
        category: "Lácteos y huevos",
        stock: 26,
        minStock: 12,
        price: 1.60,
        unit: "lt",
        supplier: "Granja La Pradera",
        location: "Refrigerador A"
      },
      {
        id: "p-5",
        sku: "LAC-002",
        name: "Huevos de Campo (docena)",
        category: "Lácteos y huevos",
        stock: 6,
        minStock: 10,
        price: 2.95,
        unit: "cja",
        supplier: "Granja La Pradera",
        location: "Refrigerador A · Nivel 2"
      },
      {
        id: "p-6",
        sku: "LAC-003",
        name: "Yogur Griego Natural 900 g",
        category: "Lácteos y huevos",
        stock: 15,
        minStock: 6,
        price: 3.10,
        unit: "und",
        supplier: "Granja La Pradera",
        location: "Refrigerador A"
      },
      {
        id: "p-7",
        sku: "BEB-001",
        name: "Jugo Natural de Naranja 1 L",
        category: "Bebidas",
        stock: 20,
        minStock: 8,
        price: 2.25,
        unit: "bot",
        supplier: "Frutales del Norte",
        location: "Pasillo 2 · Bebidas"
      },
      {
        id: "p-8",
        sku: "BEB-002",
        name: "Café Tostado Molido 250 g",
        category: "Bebidas",
        stock: 18,
        minStock: 8,
        price: 4.50,
        unit: "pq",
        supplier: "Tostadora Sierra",
        location: "Pasillo 2 · Desayuno"
      },
      {
        id: "p-9",
        sku: "SNK-001",
        name: "Pan Integral Artesanal",
        category: "Snacks y panadería",
        stock: 0,
        minStock: 8,
        price: 2.40,
        unit: "pq",
        supplier: "Panificadora Sol",
        location: "Mostrador · Pan"
      },
      {
        id: "p-10",
        sku: "SNK-002",
        name: "Mix de Frutos Secos 200 g",
        category: "Snacks y panadería",
        stock: 22,
        minStock: 8,
        price: 3.20,
        unit: "pq",
        supplier: "Alimentos del Valle",
        location: "Pasillo 2 · Snacks"
      },

      // Mascotas
      {
        id: "p-11",
        sku: "MAS-001",
        name: "Croquetas Perro Adulto Pollo 15 kg",
        category: "Alimento mascotas",
        stock: 11,
        minStock: 5,
        price: 34.50,
        unit: "bol",
        supplier: "PetNutri Distribuidora",
        location: "Zona Mascotas · Perros"
      },
      {
        id: "p-12",
        sku: "MAS-002",
        name: "Alimento Gato Salmón 3 kg",
        category: "Alimento mascotas",
        stock: 4,
        minStock: 8,
        price: 14.90,
        unit: "bol",
        supplier: "PetNutri Distribuidora",
        location: "Zona Mascotas · Gatos"
      },
      {
        id: "p-13",
        sku: "MAS-003",
        name: "Comida Húmeda Gato Atún 85 g",
        category: "Alimento mascotas",
        stock: 44,
        minStock: 18,
        price: 1.35,
        unit: "lat",
        supplier: "VetCare Mayorista",
        location: "Zona Mascotas · Gatos"
      },
      {
        id: "p-14",
        sku: "HIG-001",
        name: "Arena Sanitaria Aglomerante 5 kg",
        category: "Higiene mascota",
        stock: 0,
        minStock: 6,
        price: 7.80,
        unit: "bol",
        supplier: "VetCare Mayorista",
        location: "Zona Mascotas · Higiene"
      },
      {
        id: "p-15",
        sku: "HIG-002",
        name: "Champú Antipulgas Canino 400 ml",
        category: "Higiene mascota",
        stock: 13,
        minStock: 5,
        price: 6.20,
        unit: "bot",
        supplier: "VetCare Mayorista",
        location: "Zona Mascotas · Higiene"
      },
      {
        id: "p-16",
        sku: "ACC-001",
        name: "Galletas Premio para Perro 300 g",
        category: "Accesorios y premios",
        stock: 19,
        minStock: 8,
        price: 3.75,
        unit: "pq",
        supplier: "PetNutri Distribuidora",
        location: "Mostrador · Premios"
      },
      {
        id: "p-17",
        sku: "ACC-002",
        name: "Correa Nylon Ajustable M",
        category: "Accesorios y premios",
        stock: 5,
        minStock: 6,
        price: 8.50,
        unit: "und",
        supplier: "Mundo Mascota",
        location: "Zona Mascotas · Accesorios"
      },
      {
        id: "p-18",
        sku: "ACC-003",
        name: "Comedero Acero Inoxidable 500 ml",
        category: "Accesorios y premios",
        stock: 14,
        minStock: 5,
        price: 6.90,
        unit: "und",
        supplier: "Mundo Mascota",
        location: "Zona Mascotas · Accesorios"
      }
    ],
    movements: [
      {
        id: "m-1",
        productId: "p-11",
        productName: "Croquetas Perro Adulto Pollo 15 kg",
        sku: "MAS-001",
        type: "in",
        qty: 6,
        previousStock: 5,
        newStock: 11,
        note: "Reposición semanal PetNutri",
        date: hoursAgoIso(1.5)
      },
      {
        id: "m-2",
        productId: "p-12",
        productName: "Alimento Gato Salmón 3 kg",
        sku: "MAS-002",
        type: "out",
        qty: 3,
        previousStock: 7,
        newStock: 4,
        note: "Ventas mostrador turno tarde",
        date: hoursAgoIso(4)
      },
      {
        id: "m-3",
        productId: "p-14",
        productName: "Arena Sanitaria Aglomerante 5 kg",
        sku: "HIG-001",
        type: "out",
        qty: 4,
        previousStock: 4,
        newStock: 0,
        note: "Últimas bolsas vendidas — pedir reposición",
        date: hoursAgoIso(8)
      },
      {
        id: "m-4",
        productId: "p-4",
        productName: "Leche Entera Fresca 1 L",
        sku: "LAC-001",
        type: "in",
        qty: 16,
        previousStock: 10,
        newStock: 26,
        note: "Entrega fresca Granja La Pradera",
        date: hoursAgoIso(19)
      },
      {
        id: "m-5",
        productId: "p-9",
        productName: "Pan Integral Artesanal",
        sku: "SNK-001",
        type: "out",
        qty: 6,
        previousStock: 6,
        newStock: 0,
        note: "Venta completa del día",
        date: hoursAgoIso(27)
      },
      {
        id: "m-6",
        productId: "p-5",
        productName: "Huevos de Campo (docena)",
        sku: "LAC-002",
        type: "adjust",
        qty: 6,
        previousStock: 8,
        newStock: 6,
        note: "Conteo físico (2 cajas con cáscara rota)",
        date: hoursAgoIso(42)
      }
    ],
    sales: createInitialSales()
  };
}

function loadState() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return createInitialState();
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed.products) || !Array.isArray(parsed.categories) || !Array.isArray(parsed.movements)) {
      return createInitialState();
    }
    if (!parsed.categoryLines || typeof parsed.categoryLines !== "object") {
      parsed.categoryLines = { ...DEFAULT_CATEGORY_LINES };
    }
    if (!Array.isArray(parsed.sales)) {
      parsed.sales = createInitialSales();
    }
    return parsed;
  } catch {
    return createInitialState();
  }
}

function saveState(state) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {
    // Ignorar errores de cuota en navegadores restringidos
  }
}
