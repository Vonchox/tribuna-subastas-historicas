import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from opentelemetry.trace import Tracer

from backend.dominio import ErrorSubasta
from backend.modelos import FichaCatalogo


API_CLEVELAND = "https://openaccess-api.clevelandart.org/api/artworks"
FECHAS_CATALOGO = {
    "c. 1913": "Hacia 1913",
    "1700s": "Siglo XVIII",
    "early 1800s": "Principios del siglo XIX",
}


class CatalogoCleveland:
    def __init__(self, tracer: Tracer):
        respaldo = Path(__file__).with_name("catalogo_cleveland.json").read_text(encoding="utf-8")
        fichas = tuple(FichaCatalogo.model_validate(ficha) for ficha in json.loads(respaldo))
        self.fichas = {ficha.id: ficha for ficha in fichas}
        self.origen = "respaldo"
        self.tracer = tracer
        self.lock = Lock()

    @staticmethod
    def consultar(ficha: FichaCatalogo) -> FichaCatalogo | None:
        consulta = Request(
            f"{API_CLEVELAND}/{ficha.id}",
            headers={"Accept": "application/json", "User-Agent": "Tribuna-Educacion/1.0"},
        )
        try:
            with urlopen(consulta, timeout=4) as respuesta:
                datos = json.loads(respuesta.read(262_144))["data"]
            foto = urlsplit(datos["images"]["web"]["url"])
        except (KeyError, OSError, TypeError, ValueError):
            return None
        if datos.get("id") != ficha.id or datos.get("share_license_status") != "CC0":
            return None
        if foto.scheme != "https" or foto.hostname != "openaccess-cdn.clevelandart.org" or not foto.path.endswith(".jpg"):
            return None
        fecha = datos.get("creation_date")
        if isinstance(fecha, str) and fecha.strip():
            return ficha.model_copy(update={"fecha": FECHAS_CATALOGO.get(fecha, fecha[:80])})
        return ficha

    def listar(self, actualizar: bool = False) -> dict:
        with self.lock:
            if actualizar:
                with self.tracer.start_as_current_span("catalogo.consultar_cleveland") as span:
                    with ThreadPoolExecutor(max_workers=3) as executor:
                        verificadas = [ficha for ficha in executor.map(self.consultar, self.fichas.values()) if ficha]
                    self.fichas.update((ficha.id, ficha) for ficha in verificadas)
                    self.origen = "cleveland" if len(verificadas) == len(self.fichas) else "parcial" if verificadas else "respaldo"
                    span.set_attribute("catalogo.verificadas", len(verificadas))
            return {"origen": self.origen, "articulos": [dict(ficha.model_dump(), imagen=ficha.imagen) for ficha in self.fichas.values()]}

    def obtener(self, ficha_id: int) -> FichaCatalogo:
        with self.lock:
            ficha = self.fichas.get(ficha_id)
        if ficha is None:
            raise ErrorSubasta("FICHA_INEXISTENTE", "Ese artículo no forma parte del catálogo de Cleveland.", 404)
        return ficha
