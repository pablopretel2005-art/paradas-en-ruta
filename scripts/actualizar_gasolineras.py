"""Descarga las gasolineras de España del Ministerio y guarda solo las Repsol y Moeve (antes Cepsa).

La ejecuta GitHub Actions una vez al día. Deja el resultado en data/gasolineras.json.
Cada gasolinera es una lista: [id, marca, rótulo, dirección, localidad, lat, lon, margen, gasóleo A, gasolina 95, horario]
"""
import json, sys, time, urllib.request

URLS = [
    "https://sedeaplicaciones.minetur.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/EstacionesTerrestres/",
    "https://energia.serviciosmin.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/EstacionesTerrestres/",
]
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "es-ES,es;q=0.9",
}


def descargar():
    ultimo = None
    for intento in range(4):
        for url in URLS:
            try:
                req = urllib.request.Request(url, headers=HEADERS)
                with urllib.request.urlopen(req, timeout=120) as r:
                    return json.loads(r.read().decode("utf-8-sig"))
            except Exception as e:  # el servidor del Ministerio falla a ratos
                ultimo = e
                print(f"Fallo con {url}: {e}", file=sys.stderr)
        time.sleep(20 * (intento + 1))
    raise SystemExit(f"No se pudo descargar: {ultimo}")


def num(v):
    try:
        return round(float(str(v).replace(",", ".")), 3)
    except ValueError:
        return None


def marca(rotulo):
    r = rotulo.upper()
    if "REPSOL" in r:
        return "r"
    if "MOEVE" in r or "CEPSA" in r:
        return "m"
    return None


datos = descargar()
salida = []
for e in datos.get("ListaEESSPrecio", []):
    m = marca(e.get("Rótulo", ""))
    lat, lon = num(e.get("Latitud")), num(e.get("Longitud (WGS84)"))
    if not m or lat is None or lon is None:
        continue
    salida.append([
        e.get("IDEESS"), m, e.get("Rótulo", "").strip(), e.get("Dirección", "").strip().title(),
        e.get("Localidad", "").strip().title(), round(lat, 5), round(lon, 5), e.get("Margen", ""),
        num(e.get("Precio Gasoleo A")), num(e.get("Precio Gasolina 95 E5")), e.get("Horario", ""),
    ])

if len(salida) < 500:
    raise SystemExit(f"Solo {len(salida)} gasolineras: algo ha ido mal, no se guarda nada")

with open("data/gasolineras.json", "w", encoding="utf-8") as f:
    json.dump({"fecha": datos.get("Fecha", ""), "gasolineras": salida}, f, ensure_ascii=False, separators=(",", ":"))
print(f"Guardadas {len(salida)} gasolineras ({datos.get('Fecha', '')})")
