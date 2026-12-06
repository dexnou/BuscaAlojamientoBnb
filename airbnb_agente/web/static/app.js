/* Agente de alojamientos: frontend (vanilla JS) */
"use strict";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (n, dec = 0) => n == null ? "—" : Number(n).toLocaleString("es-AR", { maximumFractionDigits: dec, minimumFractionDigits: 0 });
const fmtRating = (n) => n == null ? "—" : Number(n).toLocaleString("es-AR", { minimumFractionDigits: 1, maximumFractionDigits: 2 });
const metros =(m) => m == null ? null : m < 1000 ? `${fmt(m)} m` : `${fmt(m / 1000, 1)} km`;
const foto = (url, w = 720) => url ? (url.includes("?") ? url : `${url}?im_w=${w}`) : "";

const estado = {
  opciones: null,
  actual: null,      // id de la búsqueda abierta
  datos: null,       // respuesta completa de /api/busquedas/{id}
  tab: "con_resenas",
  vista: "grilla",
  poll: null,
  mapa: null,
  capaMapa: null,
};

async function api(url, opts = {}) {
  const r = await fetch(url, { headers: { "Content-Type": "application/json" }, ...opts });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(j.detail || "Error"), { datos: j, status: r.status });
  return j;
}

/* =========================================================================
   Formulario
   ========================================================================= */

async function cargarOpciones() {
  const o = await api("/api/opciones");
  estado.opciones = o;
  $("#sel-moneda").innerHTML = o.monedas.map((m) => `<option>${m}</option>`).join("");
  $("#sel-zona").innerHTML += o.zonas.map((z) => `<option value="${esc(z.clave)}">${esc(z.descripcion)}</option>`).join("");
  const chip = (name, c) => `<label class="chip"><input type="checkbox" name="${name}" value="${esc(c.clave)}"><span>${esc(c.etiqueta)}</span></label>`;
  $("#chips-propiedad").innerHTML = o.tipos_propiedad.map((c) => chip("tipos_propiedad", c)).join("");
  $("#chips-servicios").innerHTML = o.servicios.map((c) => chip("servicios", c)).join("");
}

function leerFormulario() {
  const f = $("#form-busqueda");
  const d = {};
  const num = (n) => { const v = f.elements[n].value; return v === "" ? null : Number(v); };
  d.nombre = f.nombre.value.trim() || null;
  d.lugares = f.lugares.value.split("\n").map((s) => s.trim()).filter(Boolean);
  d.zona = f.zona.value || null;
  d.radio_km = num("radio_km");
  d.checkin = f.checkin.value || null;
  d.checkout = f.checkout.value || null;
  for (const n of ["adultos", "ninos", "bebes", "mascotas"]) d[n] = num(n) ?? 0;
  if (!d.adultos) d.adultos = 1;
  for (const n of ["precio_min", "precio_max", "dormitorios_min", "camas_min", "banos_min", "cerca_playa_m", "rating_min", "resenas_min"]) d[n] = num(n);
  d.moneda = f.moneda.value;
  d.precio_tipo = f.querySelector("[name=precio_tipo]:checked").value;
  d.tipo_alojamiento = f.querySelector("[name=tipo_alojamiento]:checked").value;
  d.tipos_propiedad = $$("[name=tipos_propiedad]:checked", f).map((x) => x.value);
  d.servicios = $$("[name=servicios]:checked", f).map((x) => x.value);
  for (const n of ["frente_playa", "frente_agua", "distancia_playa", "incluir_sin_resenas", "favorito_huespedes",
                   "reserva_inmediata", "cancelacion_flexible", "exhaustivo", "detalles", "mostrar_navegador",
                   "limitar_a_zona"]) d[n] = f.elements[n].checked;
  d.palabras_clave = f.palabras_clave.value.split(",").map((s) => s.trim()).filter(Boolean);
  d.paginas_max = num("paginas_max");
  d.detalles_max = num("detalles_max") ?? 40;
  return d;
}

function cargarEnFormulario(p) {
  const f = $("#form-busqueda");
  f.reset();
  const set = (n, v) => { if (f.elements[n]) f.elements[n].value = v ?? ""; };
  set("nombre", p.nombre);
  set("lugares", (p.lugares || []).join("\n"));
  set("zona", p.zona);
  for (const n of ["radio_km", "checkin", "checkout", "adultos", "ninos", "bebes", "mascotas", "precio_min", "precio_max",
                   "moneda", "dormitorios_min", "camas_min", "banos_min", "cerca_playa_m", "rating_min", "resenas_min",
                   "paginas_max", "detalles_max"]) set(n, p[n]);
  const ptipo = f.querySelector(`[name=precio_tipo][value="${p.precio_tipo || "noche"}"]`);
  if (ptipo) ptipo.checked = true;
  const tipo = f.querySelector(`[name=tipo_alojamiento][value="${p.tipo_alojamiento || "cualquiera"}"]`);
  if (tipo) tipo.checked = true;
  $$("[name=tipos_propiedad]", f).forEach((x) => (x.checked = (p.tipos_propiedad || []).includes(x.value)));
  $$("[name=servicios]", f).forEach((x) => (x.checked = (p.servicios || []).includes(x.value)));
  for (const n of ["frente_playa", "frente_agua", "distancia_playa", "incluir_sin_resenas", "favorito_huespedes",
                   "reserva_inmediata", "cancelacion_flexible", "exhaustivo", "detalles", "mostrar_navegador",
                   "limitar_a_zona"]) f.elements[n].checked = p[n] ?? f.elements[n].defaultChecked;
  set("palabras_clave", (p.palabras_clave || []).join(", "));
  actualizarAyudas();
  $("#panel").scrollTo({ top: 0, behavior: "smooth" });
}

function actualizarAyudas() {
  const f = $("#form-busqueda");
  $("#pag-valor").textContent = f.paginas_max.value;
  $("#campo-detalles-max").hidden = !f.detalles.checked;
  const n = $$("[name=servicios]:checked", f).length;
  $("#cont-servicios").textContent = n ? `· ${n}` : "";
  const z = estado.opciones?.zonas.find((x) => x.clave === f.zona.value);
  $("#zona-ayuda").textContent = z ? `Incluye: ${z.lugares.map((l) => l.split(",")[0]).join(", ")}` : "";
  ayudaPrecio(f);
}

function nochesEntre(desde, hasta) {
  if (!desde || !hasta) return null;
  const n = Math.round((new Date(hasta) - new Date(desde)) / 86400000);
  return n > 0 ? n : null;
}

/* Muestra la equivalencia total <-> por noche mientras se escribe */
function ayudaPrecio(f) {
  const caja = $("#precio-ayuda");
  const total = f.querySelector("[name=precio_tipo]:checked").value === "total";
  const noches = nochesEntre(f.checkin.value, f.checkout.value);
  const mon = f.moneda.value || "";
  const valores = [["mín", f.precio_min.value], ["máx", f.precio_max.value]].filter(([, v]) => v !== "");
  $$("[name=precio_min], [name=precio_max]", f).forEach((i) => (i.placeholder = total ? "total" : "por noche"));
  caja.classList.remove("error");
  if (total && !noches) {
    caja.textContent = "Para usar el precio total poné las fechas de llegada y salida (sección 02).";
    caja.classList.add("error");
    return;
  }
  if (!valores.length) {
    caja.textContent = total ? `Precio total por las ${noches} noches, con tarifas incluidas.` : "";
    return;
  }
  if (!noches) { caja.textContent = ""; return; }
  caja.textContent = valores.map(([k, v]) => total
    ? `${k}: ${fmt(v)} ${mon} en ${noches} noches ≈ ${fmt(v / noches)} ${mon} por noche`
    : `${k}: ${fmt(v)} ${mon}/noche ≈ ${fmt(v * noches)} ${mon} por las ${noches} noches`).join(" · ");
}

/* Precio de un anuncio en la unidad de la búsqueda (por noche o total) */
function esBusquedaTotal() {
  const p = estado.datos?.parametros || {};
  return p.precio_tipo === "total" && !!nochesEntre(p.checkin, p.checkout);
}
function precioComparable(a) {
  if (!esBusquedaTotal()) return a.precio_noche;
  const p = estado.datos.parametros;
  const n = nochesEntre(p.checkin, p.checkout);
  if (a.precio_total != null && a.noches_precio === n) return a.precio_total;
  return a.precio_noche != null ? a.precio_noche * n : null;
}

function iniciarFormulario() {
  const f = $("#form-busqueda");
  f.addEventListener("input", actualizarAyudas);
  f.addEventListener("change", actualizarAyudas);
  $$(".atajos button").forEach((b) => b.addEventListener("click", () => {
    f.elements[b.parentElement.dataset.campo].value = b.dataset.v;
  }));
  f.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const btn = $("#btn-buscar");
    const errores = $("#errores");
    errores.hidden = true;
    btn.disabled = true;
    try {
      const { id } = await api("/api/busquedas", { method: "POST", body: JSON.stringify(leerFormulario()) });
      $("#panel").classList.remove("abierto");
      await cargarHistorial();
      abrirBusqueda(id);
    } catch (e) {
      const lista = e.datos?.errores || [e.message];
      errores.innerHTML = "<b>Revisá esto:</b><br>" + lista.map((x) => esc(x.replace(/^Value error, /, ""))).join("<br>");
      errores.hidden = false;
    } finally {
      btn.disabled = false;
    }
  });
  // no permitir fechas pasadas
  const hoy = new Date();
  f.checkin.min = f.checkout.min = hoy.toISOString().slice(0, 10);
}

/* =========================================================================
   Historial
   ========================================================================= */

async function cargarHistorial() {
  const lista = await api("/api/busquedas");
  const ul = $("#lista-historial");
  if (!lista.length) {
    ul.innerHTML = `<li class="historial-vacio">Todavía no hiciste ninguna búsqueda.</li>`;
    return lista;
  }
  ul.innerHTML = lista.map((s) => `
    <li class="${s.id === estado.actual ? "activa" : ""}">
      <button type="button" data-id="${esc(s.id)}">
        <span class="h-titulo">${esc(s.titulo)}</span>
        <span class="h-meta">
          <span class="estado estado-${esc(s.estado)}">${esc(s.estado)}${s.estado === "ejecutando" ? ` ${Math.round(s.porcentaje || 0)}%` : ""}</span>
          ${s.total != null ? `<span>${s.total} lugares</span>` : ""}
          <span>${esc((s.inicio || s.id.slice(0, 15)).replace("T", " ").slice(0, 16))}</span>
        </span>
      </button>
    </li>`).join("");
  $$("button", ul).forEach((b) => b.addEventListener("click", () => abrirBusqueda(b.dataset.id)));
  return lista;
}

/* =========================================================================
   Búsqueda abierta
   ========================================================================= */

async function abrirBusqueda(id) {
  estado.actual = id;
  location.hash = id;
  $("#vista-vacia").hidden = true;
  $("#vista-busqueda").hidden = false;
  $$("#lista-historial li").forEach((li) => li.classList.toggle("activa", li.querySelector("button")?.dataset.id === id));
  clearInterval(estado.poll);
  await refrescar(true);
}

async function refrescar(primera = false) {
  const id = estado.actual;
  if (!id) return;
  let d;
  try {
    d = await api(`/api/busquedas/${encodeURIComponent(id)}`);
  } catch (e) {
    if (e.status === 404) { volverAlInicio(); return; }
    throw e;
  }
  if (id !== estado.actual) return;
  const cambioResultados = JSON.stringify(d.resultado?.resumen) !== JSON.stringify(estado.datos?.resultado?.resumen)
    || d.resultado?.generado !== estado.datos?.resultado?.generado;
  estado.datos = d;
  pintarEncabezado();
  pintarProgreso();
  if (primera || cambioResultados) pintarResultados();

  const corriendo = d.progreso?.estado === "ejecutando";
  if (corriendo && !estado.poll) {
    estado.poll = setInterval(() => refrescar().catch(console.error), 2500);
  } else if (!corriendo && estado.poll) {
    clearInterval(estado.poll); estado.poll = null;
    cargarHistorial();
  }
}

function volverAlInicio() {
  estado.actual = null; estado.datos = null;
  clearInterval(estado.poll); estado.poll = null;
  history.replaceState(null, "", location.pathname);
  $("#vista-vacia").hidden = false;
  $("#vista-busqueda").hidden = true;
  cargarHistorial();
}

function pintarEncabezado() {
  const { parametros: p = {}, resultado: r, progreso: g = {} } = estado.datos;
  const lugares = r?.resumen?.lugares || [...(p.lugares || [])];
  $("#res-titulo").textContent = r?.titulo || p.nombre || lugares.slice(0, 3).join(" · ") || "Búsqueda";
  $("#res-fecha").textContent = p.checkin ? `${fechaLinda(p.checkin)} → ${fechaLinda(p.checkout)}` : "Sin fechas fijas";
  const partes = [];
  partes.push(`<b>${p.adultos + (p.ninos || 0)}</b> huéspedes`);
  if (p.zona) {
    const z = estado.opciones?.zonas.find((x) => x.clave === p.zona);
    partes.push(`<b>${esc(z ? z.descripcion : p.zona)}</b>`);
  }
  if (lugares.length) partes.push(`${lugares.length} lugar${lugares.length > 1 ? "es" : ""}`);
  if (p.precio_min != null || p.precio_max != null) {
    const rango = `${fmt(p.precio_min ?? 0)}–${p.precio_max != null ? fmt(p.precio_max) : "∞"} ${esc(p.moneda)}`;
    partes.push(esBusquedaTotal() ? `precio total <b>${rango}</b>` : `precio/noche <b>${rango}</b>`);
  }
  if (p.cerca_playa_m) partes.push(`a ≤ <b>${metros(p.cerca_playa_m)}</b> del mar`);
  if (p.radio_km) partes.push(`radio <b>${fmt(p.radio_km, 1)} km</b>`);
  if (r?.resumen) partes.push(`${r.resumen.paginas_leidas} páginas leídas`);
  $("#res-meta").innerHTML = partes.join(" · ");
  $("#btn-cancelar").hidden = g.estado !== "ejecutando";
}

function fechaLinda(iso) {
  if (!iso) return "";
  const [a, m, d] = iso.split("-").map(Number);
  return new Date(a, m - 1, d).toLocaleDateString("es-AR", { weekday: "short", day: "numeric", month: "short" });
}

function pintarProgreso() {
  const g = estado.datos.progreso || {};
  const caja = $("#progreso");
  const visible = g.estado && g.estado !== "terminada";
  caja.hidden = !visible;
  if (visible) {
    $("#progreso-relleno").style.width = `${g.porcentaje || 0}%`;
    $("#progreso-relleno").style.animationPlayState = g.estado === "ejecutando" ? "running" : "paused";
    $("#progreso-mensaje").textContent = g.mensaje || "";
    $("#progreso-num").textContent = g.estado === "ejecutando" ? `${Math.round(g.porcentaje || 0)}% · ${g.encontrados || 0} encontrados` : g.estado;
    const pre = $("#progreso-log");
    const abajo = pre.scrollTop + pre.clientHeight >= pre.scrollHeight - 10;
    pre.textContent = (g.log || []).join("\n");
    if (abajo) pre.scrollTop = pre.scrollHeight;
  }
  const avisos = estado.datos.resultado?.avisos || [];
  $("#avisos").hidden = !avisos.length;
  $("#avisos").innerHTML = avisos.length ? `<ul>${avisos.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>` : "";
}

/* =========================================================================
   Resultados
   ========================================================================= */

function anunciosDeTab() {
  const todos = estado.datos?.resultado?.anuncios || [];
  const vis = todos.filter((a) => !a.descartado);
  switch (estado.tab) {
    case "con_resenas": return vis.filter((a) => a.estado_resenas === "con_resenas");
    case "sin_resenas": return vis.filter((a) => a.estado_resenas !== "con_resenas");
    case "descartados": return todos.filter((a) => a.descartado);
    default: return vis;
  }
}

function filtrar(lista) {
  const texto = $("#f-texto").value.trim().toLowerCase();
  const pmax = parseFloat($("#f-precio").value);
  const rmin = parseFloat($("#f-rating").value);
  const playa = parseFloat($("#f-playa").value);
  const fav = $("#f-favorito").checked;
  let out = lista.filter((a) => {
    if (texto) {
      const t = [a.titulo, a.nombre, a.ubicacion, ...(a.badges || []), a.detalles?.descripcion].join(" ").toLowerCase();
      if (!t.includes(texto)) return false;
    }
    const pa = precioComparable(a);
    if (!isNaN(pmax) && pa != null && pa > pmax) return false;
    if (!isNaN(rmin) && (a.rating ?? 0) < rmin) return false;
    if (!isNaN(playa) && (a.distancia_playa_m == null || a.distancia_playa_m > playa)) return false;
    if (fav && !a.favorito_huespedes) return false;
    return true;
  });
  const inf = (v) => (v == null ? Infinity : v);
  const orden = {
    puntaje: (a, b) => (b.puntaje ?? 0) - (a.puntaje ?? 0),
    precio_asc: (a, b) => inf(a.precio_noche) - inf(b.precio_noche),
    precio_desc: (a, b) => (b.precio_noche ?? 0) - (a.precio_noche ?? 0),
    rating: (a, b) => (b.rating_ajustado ?? 0) - (a.rating_ajustado ?? 0),
    resenas: (a, b) => (b.resenas ?? 0) - (a.resenas ?? 0),
    playa: (a, b) => inf(a.distancia_playa_m) - inf(b.distancia_playa_m),
    punto: (a, b) => inf(a.distancia_punto_m) - inf(b.distancia_punto_m),
  }[$("#f-orden").value];
  return out.sort(orden);
}

function pintarResultados() {
  $("#f-precio-etiqueta").textContent = esBusquedaTotal() ? "Máx total" : "Máx/noche";
  const r = estado.datos?.resultado;
  const todos = r?.anuncios || [];
  const vis = todos.filter((a) => !a.descartado);
  const cuenta = {
    con_resenas: vis.filter((a) => a.estado_resenas === "con_resenas").length,
    sin_resenas: vis.filter((a) => a.estado_resenas !== "con_resenas").length,
    todos: vis.length,
    descartados: todos.length - vis.length,
  };
  $$("#pestanas button").forEach((b) => {
    b.classList.toggle("activa", b.dataset.tab === estado.tab);
    b.querySelector("b").textContent = cuenta[b.dataset.tab];
  });
  $("[data-tab=descartados]").hidden = !cuenta.descartados;

  const lista = filtrar(anunciosDeTab());
  const base = anunciosDeTab().length;
  $("#conteo").textContent = !r
    ? "Todavía no hay resultados…"
    : `${lista.length}${lista.length !== base ? ` de ${base}` : ""} alojamientos${r.parcial ? " · resultados parciales, se van actualizando" : ""}`;

  if (estado.vista === "mapa") pintarMapa(lista);
  else pintarGrilla(lista);
}

function pintarGrilla(lista) {
  const grilla = $("#grilla");
  grilla.innerHTML = "";
  if (!lista.length) {
    grilla.innerHTML = `<p class="sin-resultados">Nada por acá con estos filtros.</p>`;
    return;
  }
  const tpl = $("#tpl-postal");
  const frag = document.createDocumentFragment();
  lista.slice(0, 600).forEach((a, i) => {
    const n = tpl.content.firstElementChild.cloneNode(true);
    n.style.setProperty("--i", Math.min(i, 20));
    if (a.descartado) n.classList.add("descartada");
    const fotos = a.fotos?.length ? a.fotos : [""];
    let idx = 0;
    const img = $("img", n);
    const contador = $(".foto-contador", n);
    const mostrar = () => { img.src = foto(fotos[idx]); contador.textContent = `${idx + 1}/${fotos.length}`; };
    mostrar();
    img.alt = a.titulo || "";
    const mover = (d) => (ev) => { ev.preventDefault(); ev.stopPropagation(); idx = (idx + d + fotos.length) % fotos.length; mostrar(); };
    $(".foto-nav.ant", n).onclick = mover(-1);
    $(".foto-nav.sig", n).onclick = mover(1);
    if (fotos.length < 2) { $(".foto-nav.ant", n).remove(); $(".foto-nav.sig", n).remove(); }

    $$("a", n).forEach((x) => (x.href = a.url));
    $(".postal-lugar", n).textContent = a.ubicacion || a.encontrado_en?.[0]?.split(",")[0] || "";
    $(".postal-titulo a", n).textContent = a.nombre || a.titulo || "Alojamiento";
    $(".postal-ambientes", n).textContent = [a.titulo, ...(a.ambientes_texto || [])].filter(Boolean).join(" · ");

    const sello = $(".sello", n);
    if (a.estado_resenas === "con_resenas") sello.innerHTML = `<span><b>${fmtRating(a.rating)}</b><small>${a.resenas} reseña${a.resenas === 1 ? "" : "s"}</small></span>`;
    else if (a.estado_resenas === "nuevo") { sello.classList.add("nuevo"); sello.textContent = "Nuevo"; }
    else { sello.classList.add("sin"); sello.innerHTML = `<span>Sin<br>rating</span>`; }

    const est = $(".estampilla", n);
    est.innerHTML = a.precio_noche != null
      ? `<div class="p-noche">${fmt(a.precio_noche)} <small>${esc(a.moneda)}/noche</small></div>
         <div class="p-total">${a.precio_original ? `<span class="p-tachado">${fmt(a.precio_original)}</span>` : ""}${a.noches_precio > 1 ? `${fmt(a.precio_total)} total` : ""}</div>`
      : `<div class="p-noche"><small>sin precio</small></div>`;

    const et = [];
    if (a.favorito_huespedes) et.push(`<li class="e-fav">★ Favorito</li>`);
    if (a.superanfitrion) et.push(`<li class="e-super">Superanfitrión</li>`);
    if (a.distancia_playa_m != null) et.push(`<li class="e-playa">🌊 ${metros(a.distancia_playa_m)} del mar</li>`);
    else if (a.sin_playa_cerca) et.push(`<li>sin playa cerca</li>`);
    if (a.distancia_punto_m != null) et.push(`<li class="e-punto">📍 ${metros(a.distancia_punto_m)} de la dirección</li>`);
    if (a.cancelacion_gratis) et.push(`<li>Cancelación gratis</li>`);
    if (a.detalles) et.push(`<li>✓ con detalles</li>`);
    $(".postal-etiquetas", n).innerHTML = et.join("");
    $(".postal-motivo", n).textContent = a.descartado ? `Descartado: ${a.descartado.join(", ")}` : "";
    $(".boton-detalle", n).onclick = () => abrirModal(a);
    frag.appendChild(n);
  });
  grilla.appendChild(frag);
}

/* ----- Mapa ----- */
function pintarMapa(lista) {
  if (typeof L === "undefined") {
    $("#mapa").innerHTML = `<p class="sin-resultados">No se pudo cargar el mapa (¿sin internet?).</p>`;
    return;
  }
  if (!estado.mapa) {
    estado.mapa = L.map("mapa", { scrollWheelZoom: true });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      maxZoom: 19,
      className: "teselas",
    }).addTo(estado.mapa);
  }
  setTimeout(() => estado.mapa.invalidateSize(), 50);
  if (estado.capaMapa) estado.capaMapa.remove();
  const capa = (estado.capaMapa = L.featureGroup().addTo(estado.mapa));
  for (const a of lista) {
    if (a.lat == null) continue;
    const icono = L.divIcon({
      className: "",
      html: `<span class="pin ${a.estado_resenas === "con_resenas" ? "" : "sin"}">${a.precio_noche != null ? fmt(a.precio_noche) : "?"}</span>`,
      iconSize: null,
    });
    L.marker([a.lat, a.lng], { icon: icono }).addTo(capa).bindPopup(`
      <div class="popup-mini">
        <img src="${esc(foto(a.fotos?.[0], 480))}" alt="">
        <h4>${esc(a.nombre || a.titulo)}</h4>
        <p>${esc(a.titulo || "")}<br>${a.rating ? `★ ${fmtRating(a.rating)} (${a.resenas})` : "Sin reseñas"} · ${fmt(a.precio_noche)} ${esc(a.moneda)}/noche
        ${a.distancia_playa_m != null ? `<br>🌊 ${metros(a.distancia_playa_m)} del mar` : ""}</p>
        <a class="boton-airbnb" href="${esc(a.url)}" target="_blank" rel="noopener">Ver en Airbnb ↗</a>
      </div>`);
  }
  const p = estado.datos?.parametros || {};
  for (const [nombre, c] of Object.entries(estado.datos?.resultado?.centros || {})) {
    if (p.radio_km) {
      L.marker([c.lat, c.lng], { icon: L.divIcon({ className: "", html: `<div class="centro-pin"></div>`, iconSize: [16, 16] }) })
        .addTo(capa).bindTooltip(esc(nombre));
    }
    if (p.radio_km) L.circle([c.lat, c.lng], { radius: p.radio_km * 1000, color: "#16213a", weight: 1.5, fillOpacity: 0.04, dashArray: "4 4" }).addTo(capa);
    else if (c.area) {
      const [s, w, n, e] = c.area;
      L.rectangle([[s, w], [n, e]], { color: "#16213a", weight: 1.2, fillOpacity: 0.03, dashArray: "4 4" })
        .addTo(capa).bindTooltip(`Área buscada: ${esc(nombre.split(",")[0])}`);
    }
  }
  if (capa.getLayers().length) estado.mapa.fitBounds(capa.getBounds().pad(0.08));
  else estado.mapa.setView([-37.1, -56.9], 9);
}

/* ----- Modal de detalles ----- */
function abrirModal(a) {
  const d = a.detalles;
  const fotos = (d?.fotos?.length ? d.fotos : a.fotos || []).slice(0, 20);
  const h = [];
  h.push(`<div class="m-fotos">${fotos.map((f) => `<img src="${esc(foto(f, 720))}" alt="" loading="lazy">`).join("")}</div>`);
  h.push(`<div class="m-cuerpo">`);
  h.push(`<p class="sobretitulo">${esc(a.ubicacion || "")}</p>`);
  h.push(`<h2>${esc(a.nombre || a.titulo)}</h2>`);
  h.push(`<div class="m-resumen">
    <span>${esc(d?.titulo_completo || a.titulo || "")}</span>
    <span>${esc((d?.resumen || a.ambientes_texto || []).join(" · "))}</span>
    <span>${a.rating ? `★ <b>${fmtRating(a.rating)}</b> (${a.resenas} reseñas)` : a.estado_resenas === "nuevo" ? "Nuevo" : "Sin rating"}</span>
    <span><b>${fmt(a.precio_noche)} ${esc(a.moneda)}</b>/noche${a.noches_precio > 1 ? ` · ${fmt(a.precio_total)} total` : ""}</span>
    ${a.distancia_playa_m != null ? `<span>🌊 ${metros(a.distancia_playa_m)} del mar</span>` : ""}
    <a class="boton-airbnb" href="${esc(a.url)}" target="_blank" rel="noopener">Ver en Airbnb ↗</a>
  </div>`);
  if (a.distancia_playa_m != null && d?.ubicacion_exacta === false) {
    h.push(`<p class="m-nota">Ojo: Airbnb muestra una ubicación aproximada para este anuncio, la distancia al mar puede variar unos cientos de metros.</p>`);
  }

  if (!d) {
    h.push(`<p class="m-nota">Este alojamiento no tiene detalles scrapeados. Activá “Entrar a cada anuncio” en la búsqueda para traer descripción, servicios y reseñas.</p>`);
  } else {
    if (d.destacados?.length) h.push(`<h3>Lo que destaca</h3><ul class="m-lista">${d.destacados.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`);
    if (d.descripcion) h.push(`<h3>Descripción</h3><div class="m-desc">${esc(d.descripcion)}</div>`);
    if (d.ratings_categoria?.length) {
      h.push(`<h3>Calificaciones</h3><div class="m-ratings">${d.ratings_categoria.map((c) =>
        `<div><span>${esc(c.categoria)}</span><b>${fmtRating(c.valor)}</b><i style="--v:${(c.valor || 0) * 20}%"></i></div>`).join("")}</div>`);
    }
    if (d.temas_resenas?.length) h.push(`<h3>De qué hablan las reseñas</h3><div class="m-temas">${d.temas_resenas.map((t) => `<span title="${esc(t.resumen || "")}">${esc(t.tema)} · ${t.cantidad}</span>`).join("")}</div>`);
    if (d.resenas_texto?.length) {
      h.push(`<h3>Reseñas recientes</h3><div class="m-resenas">${d.resenas_texto.slice(0, 8).map((r) =>
        `<article class="m-resena"><header>${"★".repeat(r.rating || 0)} · ${esc(r.autor || "")} · ${esc(r.fecha || "")}</header>${esc(r.texto)}</article>`).join("")}</div>`);
    }
    if (d.servicios?.length) {
      h.push(`<h3>Servicios (${d.servicios.length})</h3><ul class="m-servicios">${d.servicios.map((s) => `<li>${esc(s)}</li>`).join("")}
        ${(d.no_incluye || []).map((s) => `<li class="m-no">${esc(s)}</li>`).join("")}</ul>`);
    }
    const an = d.anfitrion || {};
    if (an.nombre) {
      h.push(`<h3>Anfitrión</h3><div class="m-host">${an.foto ? `<img src="${esc(an.foto)}" alt="">` : ""}
        <div><b>${esc(an.nombre)}</b>${an.superanfitrion ? " · Superanfitrión" : ""}${an.verificado ? " · Verificado" : ""}<br>
        <small>${esc([...(an.estadisticas || []), an.respuesta, an.tiempo_respuesta].filter(Boolean).join(" · "))}</small></div></div>`);
    }
    if (d.reglas?.length || d.seguridad?.length) {
      h.push(`<h3>Normas y seguridad</h3><ul class="m-lista">${[...(d.reglas || []), ...(d.seguridad || [])].map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`);
    }
  }
  h.push(`</div>`);
  $("#modal-cuerpo").innerHTML = h.join("");
  $("#modal").showModal();
  $("#modal").scrollTop = 0;
}

/* =========================================================================
   Arranque
   ========================================================================= */

function iniciarResultados() {
  $$("#pestanas button").forEach((b) => b.addEventListener("click", () => { estado.tab = b.dataset.tab; pintarResultados(); }));
  ["#f-texto", "#f-precio", "#f-rating", "#f-playa", "#f-favorito", "#f-orden"].forEach((s) =>
    $(s).addEventListener("input", () => pintarResultados()));
  $$(".vista-toggle button").forEach((b) => b.addEventListener("click", () => {
    estado.vista = b.dataset.vista;
    $$(".vista-toggle button").forEach((x) => x.classList.toggle("activa", x === b));
    $("#grilla").hidden = estado.vista !== "grilla";
    $("#mapa").hidden = estado.vista !== "mapa";
    pintarResultados();
  }));
  $("#btn-cancelar").onclick = async () => {
    await api(`/api/busquedas/${encodeURIComponent(estado.actual)}/cancelar`, { method: "POST" });
    refrescar(); cargarHistorial();
  };
  $("#btn-repetir").onclick = async () => {
    const { id } = await api(`/api/busquedas/${encodeURIComponent(estado.actual)}/repetir`, { method: "POST" });
    await cargarHistorial(); abrirBusqueda(id);
  };
  $("#btn-editar").onclick = () => { cargarEnFormulario(estado.datos?.parametros || {}); $("#panel").classList.add("abierto"); };
  $("#btn-borrar").onclick = async () => {
    if (!confirm("¿Borrar esta búsqueda y sus resultados?")) return;
    await api(`/api/busquedas/${encodeURIComponent(estado.actual)}`, { method: "DELETE" });
    volverAlInicio();
  };
  $("#modal-cerrar").onclick = () => $("#modal").close();
  $("#modal").addEventListener("click", (e) => { if (e.target === $("#modal")) $("#modal").close(); });
  $("#abrir-panel").onclick = () => $("#panel").classList.toggle("abierto");
}

(async function main() {
  iniciarFormulario();
  iniciarResultados();
  await cargarOpciones();
  actualizarAyudas();
  const lista = await cargarHistorial();
  const id = decodeURIComponent(location.hash.slice(1));
  if (id && lista.some((s) => s.id === id)) abrirBusqueda(id);
  // atrás/adelante del navegador o link con #id
  window.addEventListener("hashchange", () => {
    const nuevo = decodeURIComponent(location.hash.slice(1));
    if (nuevo && nuevo !== estado.actual) abrirBusqueda(nuevo);
    else if (!nuevo && estado.actual) volverAlInicio();
  });
  // refresca el historial si hay algo corriendo
  setInterval(async () => {
    const corriendo = $$("#lista-historial .estado-ejecutando").length;
    if (corriendo) cargarHistorial();
  }, 5000);
})();
