"""Navegador real (Chromium vía Playwright) para leer Airbnb como lo haría una persona."""

from __future__ import annotations

import json
import random
import time
from typing import Callable

from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright
from playwright.sync_api import TimeoutError as PWTimeout

SELECTOR_ESTADO = "script#data-deferred-state-0"


class BloqueoError(RuntimeError):
    """Airbnb no devolvió datos (captcha, bloqueo o cambio de página)."""


class Navegador:
    def __init__(
        self,
        visible: bool = False,
        pausa: tuple[float, float] = (1.5, 3.5),
        log: Callable[[str], None] = print,
    ):
        self.visible = visible
        self.pausa_rango = pausa
        self.log = log
        self._pw: Playwright | None = None
        self._browser: Browser | None = None
        self._ctx: BrowserContext | None = None
        self.page: Page | None = None
        self._ultima_carga = 0.0

    # --- ciclo de vida ----------------------------------------------------

    def __enter__(self) -> "Navegador":
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(
            headless=not self.visible,
            args=["--disable-blink-features=AutomationControlled"],
        )
        version = self._browser.version.split(".")[0]
        ua = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            f"(KHTML, like Gecko) Chrome/{version}.0.0.0 Safari/537.36"
        )
        self._ctx = self._browser.new_context(
            locale="es-AR",
            timezone_id="America/Argentina/Buenos_Aires",
            viewport={"width": 1366, "height": 900},
            user_agent=ua,
            extra_http_headers={"Accept-Language": "es-AR,es;q=0.9,en;q=0.6"},
        )
        self._ctx.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        if not self.visible:
            # No hace falta bajar imágenes/fuentes: las URLs de las fotos vienen en el JSON.
            self._ctx.route(
                "**/*",
                lambda r: r.abort() if r.request.resource_type in ("image", "media", "font") else r.continue_(),
            )
        self.page = self._ctx.new_page()
        return self

    def __exit__(self, *exc) -> None:
        for cerrar in (
            lambda: self._ctx and self._ctx.close(),
            lambda: self._browser and self._browser.close(),
            lambda: self._pw and self._pw.stop(),
        ):
            try:
                cerrar()
            except Exception:
                pass

    # --- helpers ----------------------------------------------------------

    def _esperar_turno(self) -> None:
        """Pausa aleatoria entre cargas para no martillar a Airbnb."""
        espera = random.uniform(*self.pausa_rango) - (time.time() - self._ultima_carga)
        if espera > 0:
            time.sleep(espera)

    def _leer_estado(self) -> dict | None:
        assert self.page
        try:
            self.page.wait_for_selector(SELECTOR_ESTADO, state="attached", timeout=25_000)
        except PWTimeout:
            return None
        textos = self.page.eval_on_selector_all(SELECTOR_ESTADO, "els => els.map(e => e.textContent)")
        for t in textos:
            try:
                return json.loads(t)
            except (json.JSONDecodeError, TypeError):
                continue
        return None

    def _abrir(self, url: str) -> None:
        assert self.page
        self._esperar_turno()
        self.page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        self._ultima_carga = time.time()

    def _diagnostico(self) -> str:
        assert self.page
        try:
            titulo = self.page.title()
        except Exception:
            titulo = "?"
        return f"titulo='{titulo}' url={self.page.url[:120]}"

    # --- API pública ------------------------------------------------------

    def estado_de(self, url: str, intentos: int = 3) -> dict:
        """Abre la URL y devuelve el JSON de estado de la página."""
        ultimo = ""
        for i in range(1, intentos + 1):
            try:
                self._abrir(url)
                estado = self._leer_estado()
                if estado:
                    return estado
                ultimo = "sin datos: " + self._diagnostico()
            except PWTimeout:
                ultimo = "timeout"
            except Exception as e:  # red, navegador, etc.
                ultimo = f"{type(e).__name__}: {e}"
            espera = 5 * i + random.uniform(0, 3)
            self.log(f"  ⚠ intento {i}/{intentos} falló ({ultimo}); reintento en {espera:.0f}s")
            time.sleep(espera)
        raise BloqueoError(ultimo)

    def detalle_de(self, url: str, con_resenas: bool = True) -> tuple[dict, list[dict]]:
        """Abre un anuncio. Devuelve (estado, respuestas de la API de reseñas)."""
        assert self.page
        resenas: list[dict] = []

        def al_responder(resp):
            if "StaysPdpReviewsQuery" in resp.url:
                try:
                    resenas.append(resp.json())
                except Exception:
                    pass

        self.page.on("response", al_responder)
        try:
            estado = self.estado_de(url)
            if con_resenas:
                # Las reseñas se cargan al hacer scroll
                for _ in range(5):
                    self.page.mouse.wheel(0, 1800)
                    self.page.wait_for_timeout(450)
                    if resenas:
                        break
                if not resenas:
                    self.page.wait_for_timeout(1200)
        finally:
            self.page.remove_listener("response", al_responder)
        return estado, resenas
