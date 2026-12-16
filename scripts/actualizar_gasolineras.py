"""Descarga las gasolineras Repsol y Moeve (antes Cepsa) de España y las guarda en data/gasolineras.json.

La ejecuta GitHub Actions una vez al día.
1. Intenta los datos del Ministerio (traen precios). Su servidor suele rechazar a GitHub, así que:
2. Si falla, usa OpenStreetMap (Overpass), que tiene las gasolineras con su marca pero sin precios.

Cada gasolinera es una lista: [id, marca, rótulo, dirección, localidad, lat, lon, margen, gasóleo A, gasolina 95, horario]
"""
import json, sys, time, urllib.parse, urllib.request

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
UA_OSM = "paradas-en-ruta/1.0 (+https://github.com/pablopretel2005-art/paradas-en-ruta)"
MINISTERIO = "https://sedeaplicaciones.minetur.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/EstacionesTerrestres/"
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
CONSULTA = """[out:json][timeout:240];
area["ISO3166-1"="ES"][admin_level=2]->.es;
nwr["amenity"="fuel"](area.es);
out center tags;"""


def marca(*textos):
    t = " ".join(x for x in textos if x).upper()
    if "REPSOL" in t:
        return "r"
    if "MOEVE" in t or "CEPSA" in t:
        return "m"
    return None


def num(v):
    try:
        return round(float(str(v).replace(",", ".")), 3)
    except (TypeError, ValueError):
        return None


def get(url, data=None, timeout=90, ua=UA):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": ua, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8-sig"))


def del_ministerio():
    datos = get(MINISTERIO, timeout=60)
    out = []
    for e in datos.get("ListaEESSPrecio", []):
        m = marca(e.get("Rótulo", ""))
        lat, lon = num(e.get("Latitud")), num(e.get("Longitud (WGS84)"))
        if m and lat is not None and lon is not None:
            out.append([e.get("IDEESS"), m, e.get("Rótulo", "").strip(), e.get("Dirección", "").strip().title(),
                        e.get("Localidad", "").strip().title(), round(lat, 5), round(lon, 5), e.get("Margen", ""),
                        num(e.get("Precio Gasoleo A")), num(e.get("Precio Gasolina 95 E5")), e.get("Horario", "")])
    return out, "Ministerio " + datos.get("Fecha", "")


def de_osm():
    ultimo = None
    for intento in range(3):
        for url in OVERPASS:
            try:
                datos = get(url, urllib.parse.urlencode({"data": CONSULTA}).encode(), timeout=300, ua=UA_OSM)
                break
            except Exception as e:
                ultimo = e
                print(f"Fallo con {url}: {e}", file=sys.stderr)
        else:
            time.sleep(30 * (intento + 1))
            continue
        break
    else:
        raise SystemExit(f"No se pudo descargar de OpenStreetMap: {ultimo}")
    out = []
    for e in datos.get("elements", []):
        t = e.get("tags", {})
        m = marca(t.get("brand"), t.get("name"), t.get("operator"))
        lat = e.get("lat", e.get("center", {}).get("lat"))
        lon = e.get("lon", e.get("center", {}).get("lon"))
        if not m or lat is None or lon is None:
            continue
        calle = " ".join(x for x in [t.get("addr:street"), t.get("addr:housenumber")] if x)
        pueblo = t.get("addr:city") or t.get("addr:place") or ""
        out.append([f"osm{e['type'][0]}{e['id']}", m, t.get("name") or t.get("brand") or "", calle, pueblo,
                    round(lat, 5), round(lon, 5), "", None, None, t.get("opening_hours", "")])
    return out, "OpenStreetMap " + time.strftime("%d/%m/%Y")


try:
    gasolineras, fuente = del_ministerio()
    if len(gasolineras) < 500:
        raise ValueError(f"solo {len(gasolineras)}")
except Exception as e:
    print(f"El Ministerio no responde ({e}); uso OpenStreetMap", file=sys.stderr)
    gasolineras, fuente = de_osm()

if len(gasolineras) < 500:
    raise SystemExit(f"Solo {len(gasolineras)} gasolineras: algo ha ido mal, no se guarda nada")

with open("data/gasolineras.json", "w", encoding="utf-8") as f:
    json.dump({"fecha": fuente, "gasolineras": gasolineras}, f, ensure_ascii=False, separators=(",", ":"))
print(f"Guardadas {len(gasolineras)} gasolineras ({fuente})")
