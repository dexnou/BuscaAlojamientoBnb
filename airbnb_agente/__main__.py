"""Línea de comandos.

    python -m airbnb_agente buscar --lugar "Pinamar" --desde 2027-01-10 --hasta 2027-01-17 ...
    python -m airbnb_agente buscar --config config/ejemplo_busqueda.json
    python -m airbnb_agente web
    python -m airbnb_agente opciones
    python -m airbnb_agente listar
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError


def _lista(v: str) -> list[str]:
    return [x.strip() for x in v.split(",") if x.strip()]


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="airbnb_agente", description="Scraper de Airbnb con frontend local")
    sub = ap.add_subparsers(dest="comando", required=True)

    b = sub.add_parser("buscar", help="Ejecutar una búsqueda")
    b.add_argument("--config", type=Path, help="JSON con los parámetros (ver config/ejemplo_busqueda.json)")
    b.add_argument("--carpeta", type=Path, help=argparse.SUPPRESS)  # usado por el servidor web
    b.add_argument("--nombre")
    b.add_argument("--lugar", action="append", dest="lugares", help="Repetible: --lugar Pinamar --lugar Cariló")
    b.add_argument("--zona", help="Zona predefinida (ver 'opciones')")
    b.add_argument("--radio-km", type=float, dest="radio_km")
    b.add_argument("--sin-limitar-zona", action="store_false", default=None, dest="limitar_a_zona",
                   help="Buscar por texto como Airbnb, sin restringir al área de cada lugar")
    b.add_argument("--desde", dest="checkin", help="AAAA-MM-DD")
    b.add_argument("--hasta", dest="checkout", help="AAAA-MM-DD")
    b.add_argument("--adultos", type=int)
    b.add_argument("--ninos", type=int)
    b.add_argument("--bebes", type=int)
    b.add_argument("--mascotas", type=int)
    b.add_argument("--precio-min", type=float, dest="precio_min", help="Por noche (o total con --precio-total)")
    b.add_argument("--precio-max", type=float, dest="precio_max", help="Por noche (o total con --precio-total)")
    b.add_argument("--precio-total", action="store_const", const="total", dest="precio_tipo",
                   help="Interpretar --precio-min/--precio-max como total de la estadía")
    b.add_argument("--moneda")
    b.add_argument("--tipo", dest="tipo_alojamiento", choices=["cualquiera", "entero", "privado"])
    b.add_argument("--propiedad", type=_lista, dest="tipos_propiedad", help="casa,departamento,...")
    b.add_argument("--dormitorios", type=int, dest="dormitorios_min")
    b.add_argument("--camas", type=int, dest="camas_min")
    b.add_argument("--banos", type=int, dest="banos_min")
    b.add_argument("--servicios", type=_lista, help="wifi,pileta,aire_acondicionado,...")
    b.add_argument("--frente-playa", action="store_true", default=None, dest="frente_playa")
    b.add_argument("--frente-agua", action="store_true", default=None, dest="frente_agua")
    b.add_argument("--favoritos", action="store_true", default=None, dest="favorito_huespedes")
    b.add_argument("--reserva-inmediata", action="store_true", default=None, dest="reserva_inmediata")
    b.add_argument("--cancelacion-flexible", action="store_true", default=None, dest="cancelacion_flexible")
    b.add_argument("--cerca-playa", type=int, dest="cerca_playa_m", help="Metros máximos a la playa/costa")
    b.add_argument("--distancia-playa", action="store_true", default=None, dest="distancia_playa")
    b.add_argument("--palabras", type=_lista, dest="palabras_clave", help="Ej: 'vista al mar,quincho'")
    b.add_argument("--rating-min", type=float, dest="rating_min")
    b.add_argument("--resenas-min", type=int, dest="resenas_min")
    b.add_argument("--solo-con-resenas", action="store_false", default=None, dest="incluir_sin_resenas")
    b.add_argument("--paginas", type=int, dest="paginas_max")
    b.add_argument("--exhaustivo", action="store_true", default=None)
    b.add_argument("--detalles", action="store_true", default=None)
    b.add_argument("--detalles-max", type=int, dest="detalles_max")
    b.add_argument("--dominio")
    b.add_argument("--ver-navegador", action="store_true", default=None, dest="mostrar_navegador")

    w = sub.add_parser("web", help="Abrir el frontend")
    w.add_argument("--puerto", type=int, default=8000)
    w.add_argument("--no-abrir", action="store_true")

    sub.add_parser("opciones", help="Ver servicios, tipos y zonas disponibles")
    sub.add_parser("listar", help="Listar búsquedas guardadas")
    return ap


def cmd_buscar(args: argparse.Namespace) -> int:
    from .almacen import escribir_json, nueva_carpeta
    from .buscador import ejecutar_busqueda
    from .modelos import Busqueda

    datos: dict = {}
    if args.config:
        datos = json.loads(args.config.read_text(encoding="utf-8"))
    for k, v in vars(args).items():
        if k in ("comando", "config", "carpeta") or v is None:
            continue
        datos[k] = v
    try:
        b = Busqueda(**datos)
    except ValidationError as e:
        print("❌ Parámetros inválidos:")
        for err in e.errors():
            print(f"   - {'.'.join(str(x) for x in err['loc']) or 'general'}: {err['msg']}")
        return 2

    if args.carpeta:
        carpeta = args.carpeta
        carpeta.mkdir(parents=True, exist_ok=True)
        escribir_json(carpeta / "parametros.json", b.model_dump(mode="json"))
    else:
        carpeta = nueva_carpeta(b)
    print(f"📁 Resultados en: {carpeta}")
    datos = ejecutar_busqueda(b, carpeta)
    r = datos["resumen"]
    print()
    print(f"Con reseñas: {r['con_resenas']} | Sin reseñas/nuevos: {r['sin_resenas']} | Descartados: {r['descartados']}")
    for a in [x for x in datos["anuncios"] if not x.get("descartado")][:10]:
        rating = f"★{a['rating']:.2f} ({a['resenas']})" if a.get("rating") else "sin reseñas"
        precio = f"{a['precio_noche']:,.0f} {a['moneda']}/noche" if a.get("precio_noche") else "?"
        if a.get("precio_total") and (a.get("noches_precio") or 0) > 1:
            precio += f" ({a['precio_total']:,.0f} total)"
        playa = f" · {a['distancia_playa_m']} m playa" if a.get("distancia_playa_m") is not None else ""
        print(f"  [{a['puntaje']:5.1f}] {a['titulo']} — {rating} — {precio}{playa}\n          {a['url']}")
    print(f"\nAbrí el frontend con:  python -m airbnb_agente web   (búsqueda: {carpeta.name})")
    return 0


def cmd_opciones() -> int:
    from .filtros import ETIQUETAS, SERVICIOS, TIPOS_PROPIEDAD
    from .modelos import cargar_zonas

    print("Servicios (--servicios):")
    for k, (_, e) in SERVICIOS.items():
        print(f"  {k:20} {e}")
    print("\nTipos de propiedad (--propiedad):")
    for k, (_, e) in TIPOS_PROPIEDAD.items():
        print(f"  {k:20} {e}")
    print("\nEtiquetas:")
    for k, (_, e) in ETIQUETAS.items():
        print(f"  --{k.replace('_', '-'):18} {e}")
    print("\nZonas (--zona):")
    for k, z in cargar_zonas().items():
        print(f"  {k:24} {z['descripcion']} ({len(z['lugares'])} lugares)")
    return 0


def cmd_listar() -> int:
    from .almacen import listar

    for s in listar():
        total = s["total"] if s["total"] is not None else "-"
        print(f"{s['id']:60} {s['estado']:11} {total:>5} resultados")
    return 0


def cmd_web(args: argparse.Namespace) -> int:
    import threading
    import webbrowser

    import uvicorn

    from .web.servidor import app

    url = f"http://127.0.0.1:{args.puerto}"
    print(f"🌐 Frontend en {url}  (Ctrl+C para cerrar)")
    if not args.no_abrir:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host="127.0.0.1", port=args.puerto, log_level="warning")
    return 0


def main(argv: list[str] | None = None) -> int:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # emojis en la consola de Windows
        except Exception:
            pass
    args = _parser().parse_args(argv)
    if args.comando == "buscar":
        return cmd_buscar(args)
    if args.comando == "web":
        return cmd_web(args)
    if args.comando == "opciones":
        return cmd_opciones()
    if args.comando == "listar":
        return cmd_listar()
    return 1


if __name__ == "__main__":
    sys.exit(main())
