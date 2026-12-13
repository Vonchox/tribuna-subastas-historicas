from typing import Protocol

from backend.modelos import FichaCatalogo, Importacion, Lote, NuevoLote


class ErrorSubasta(Exception):
    def __init__(self, codigo: str, mensaje: str, http: int = 409, **datos: int):
        super().__init__(mensaje)
        self.codigo = codigo
        self.http = http
        self.datos = datos


# SOLID (O, L): cada política implementa el mismo contrato y puede participar en la validación.
class ReglaPuja(Protocol):
    def validar(self, monto: int, minimo: int, saldo: int) -> None: ...


class ImporteMinimo:
    def validar(self, monto: int, minimo: int, saldo: int) -> None:
        if monto < minimo:
            raise ErrorSubasta("PUJA_INSUFICIENTE", f"La nueva puja mínima es de {minimo} créditos.", minimo=minimo)


class SaldoDisponible:
    def validar(self, monto: int, minimo: int, saldo: int) -> None:
        if monto > saldo:
            raise ErrorSubasta("SALDO_INSUFICIENTE", "La oferta supera tus créditos disponibles.", saldo=saldo)


# SOLID (I): el importador recibe solo las operaciones que necesita de sus colaboradores.
class OrigenCatalogo(Protocol):
    def obtener(self, ficha_id: int) -> FichaCatalogo: ...


class RegistroLotes(Protocol):
    def registrar(
        self, datos: NuevoLote, *, foto: bytes | None = None,
        imagen_catalogo: str | None = None, fuente: str | None = None,
    ) -> Lote: ...


# SOLID (D): el caso de uso depende de contratos, sin ligar la importación a HTTP ni a SQLite.
def importar_lote(catalogo: OrigenCatalogo, registro: RegistroLotes, entrada: Importacion) -> Lote:
    ficha = catalogo.obtener(entrada.ficha_id)
    lote = NuevoLote(
        titulo=ficha.titulo, descripcion=ficha.descripcion,
        base=entrada.base, incremento=entrada.incremento,
    )
    return registro.registrar(lote, imagen_catalogo=ficha.imagen, fuente=ficha.fuente)
