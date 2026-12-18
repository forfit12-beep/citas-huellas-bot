import os
import random
import time

import requests
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
NIE = os.environ["NIE"]
NOMBRE = os.environ["NOMBRE"]
PAIS = os.environ["PAIS"]
PROVINCIAS = [p.strip() for p in os.getenv(
    "PROVINCIAS", "Navarra").split(",")]
INTERVALO = max(3, int(os.getenv("INTERVALO_MIN", "5"))) * 60
HEADLESS = os.getenv("HEADLESS", "1") == "1"
TRAMITE_CLAVE = os.getenv("TRAMITE_CLAVE", "TOMA DE HUELLAS").upper()

URL = "https://icp.administracionelectronica.gob.es/icpplustieb/index.html"
TIMEOUT = 90000

def telegram(msg):
    try:
        requests.post(
            f"https://api.telegram.org/bot{TOKEN}/sendMessage",
            data={"chat_id": CHAT_ID, "text": msg}, timeout=15)
    except Exception as e:
        print("Error enviando a Telegram:", e)

def telegram_foto(page, texto):
    try:
        foto = page.screenshot(full_page=True)
        requests.post(
            f"https://api.telegram.org/bot{TOKEN}/sendPhoto",
            data={"chat_id": CHAT_ID, "caption": texto},
            files={"photo": ("cita.png", foto, "image/png")},
            timeout=30)
    except Exception as e:
        print("Error enviando foto:", e)
        telegram(texto)

def elegir_por_texto(page, selector, clave):
    opciones = page.locator(f"{selector} option").all_inner_texts()
    for texto in opciones:
        if clave.upper() in texto.upper():
            page.select_option(selector, label=texto.strip())
            return
    raise RuntimeError(f"No encontre '{clave}' en {selector}")

def comprobar(browser, provincia):
    ctx = browser.new_context(locale="es-ES")
    page = ctx.new_page()
    page.set_default_timeout(TIMEOUT)
    paso = "inicio"
    try:
        page.goto(URL, wait_until="commit", timeout=90000)
        paso = "provincia"
        elegir_por_texto(page, "select#form", provincia)
        page.click("#btnAceptar")

        paso = "tramite"
        elegir_por_texto(page, "select#tramiteGrupo\\[0\\]", TRAMITE_CLAVE)
        page.click("#btnAceptar")

        paso = "entrar"
        page.click("#btnEntrar")

        paso = "datos"
        page.fill("#txtIdCitado", NIE)
        page.fill("#txtDesCitado", NOMBRE)
        elegir_por_texto(page, "#txtPaisNac", PAIS)
        page.click("#btnEnviar")

        paso = "solicitar cita"
        page.click("#btnEnviar")
        page.wait_for_load_state("networkidle")

        texto = page.inner_text("body").lower()
        if "captcha" in texto or page.locator("iframe[src*='recaptcha']").count():
            return "captcha", page, ctx
        if "no hay citas disponibles" in texto:
            ctx.close()
            return "sin_cita", None, None
        return "cita", page, ctx
    except (PWTimeout, RuntimeError) as e:
        telegram(f"Fallo en {provincia}, paso '{paso}': {e}")
        ctx.close()
        return "error", None, None
def telegram_foto(page, texto):
    try:
        foto = page.screenshot(full_page=True)
        requests.post(
            f"https://api.telegram.org/bot{TOKEN}/sendPhoto",
            data={"chat_id": CHAT_ID, "caption": texto},
            files={"photo": ("cita.png", foto, "image/png")},
            timeout=30)
    except Exception as e:
        print("Error enviando foto:", e)
        telegram(texto)

def foto_prueba(browser):
    ctx = browser.new_context(viewport={"width": 800, "height": 600})
    page = ctx.new_page()
    page.set_content("<div style='font-family:Arial;text-align:center;padding-top:120px'><h1 style='color:green;font-size:60px'>HAY CITA</h1><h2 style='font-size:40px'>Navarra - Toma de huellas</h2><p style='font-size:30px'>ESTO ES UNA PRUEBA</p></div>")
    telegram_foto(page, "PRUEBA: HAY CITA en Navarra. Asi te llegara cuando encuentre hueco")
    ctx.close(
        
    )
def servidor_salud():
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, *a):
            pass

    HTTPServer(("0.0.0.0", int(os.environ["PORT"])), H).serve_forever()

def main():
    if os.getenv("PORT"):
        import threading
        threading.Thread(target=servidor_salud, daemon=True).start()
    telegram(f"Bot iniciado. Vigilando: {', '.join(PROVINCIAS)}")
    avisadas = set()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=HEADLESS)
                        foto_prueba(browser)
        while True:
            for prov in PROVINCIAS:
                estado, page, ctx = comprobar(browser, prov)
                print(time.strftime("%H:%M:%S"), prov, estado)
                if estado in ("cita", "captcha"):
                    if prov not in avisadas:
                        etiqueta = "HAY CITA" if estado == "cita" else "Posible cita (captcha)"
                        msg = f"{etiqueta} en {prov}. Entra ya: {URL}"
                        if page:
                            telegram_foto(page, msg)
                        else:
                            telegram(msg)
                        avisadas.add(prov)
                    if ctx:
                        ctx.close()
                elif estado == "sin_cita":
                    avisadas.discard(prov)
                time.sleep(random.uniform(8, 20))
            time.sleep(INTERVALO + random.uniform(0, 30))

if __name__ == "__main__":
    main()
