import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from opentelemetry.trace import Tracer

from backend.dominio import ErrorSubasta, ReglaPuja
from backend.modelos import Detalle, FichaCatalogo, Lote, NuevoLote, Puja


LECTURA = """SELECT l.*, (SELECT count(*) FROM pujas p WHERE p.lote_id = l.id) AS total_pujas
             FROM lotes l"""
CREDITO_INICIAL = 500
POSTORES = {"postor1": "Postor 1", "postor2": "Postor 2"}


def resumir(fila: sqlite3.Row) -> Lote:
    lote_id = fila["id"]
    return Lote(
        id=lote_id, titulo=fila["titulo"], descripcion=fila["descripcion"], estado=fila["estado"],
        base=fila["base"], incremento=fila["incremento"], precio=fila["precio"],
        minimo=fila["precio"] + fila["incremento"], lider=fila["ganador"],
        imagen=fila["imagen_catalogo"] or f"/api/lotes/{lote_id}/foto",
        fuente=fila["fuente"], total_pujas=fila["total_pujas"],
    )


# SOLID (S): el repositorio conserva el estado y los límites de cada transacción.
class Repositorio:
    def __init__(self, ruta: Path, tracer: Tracer, reglas: Sequence[ReglaPuja]):
        self.ruta = ruta
        self.tracer = tracer
        self.reglas = reglas

    @contextmanager
    def conexion(self) -> Iterator[sqlite3.Connection]:
        conexion = sqlite3.connect(self.ruta, isolation_level=None, timeout=5)
        try:
            conexion.row_factory = sqlite3.Row
            conexion.execute("PRAGMA foreign_keys = ON")
            conexion.execute("PRAGMA synchronous = FULL")
            yield conexion
        finally:
            conexion.close()

    @contextmanager
    def transaccion(self, *, escritura: bool = True) -> Iterator[sqlite3.Connection]:
        with self.conexion() as conexion:
            conexion.execute("BEGIN IMMEDIATE" if escritura else "BEGIN")
            try:
                yield conexion
                conexion.execute("COMMIT")
            except BaseException:
                if conexion.in_transaction:
                    conexion.execute("ROLLBACK")
                raise

    def iniciar(self, ejemplos: tuple[FichaCatalogo, ...]) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        with self.conexion() as sql:
            sql.execute("PRAGMA journal_mode = WAL")
            sql.executescript(Path(__file__).with_name("esquema.sql").read_text(encoding="utf-8"))
        with self.transaccion() as sql:
            sql.executemany(
                "INSERT OR IGNORE INTO cuentas(usuario, nombre, saldo) VALUES (?, ?, ?)",
                ((usuario, nombre, CREDITO_INICIAL) for usuario, nombre in POSTORES.items()),
            )
            if not ejemplos or not sql.execute("INSERT OR IGNORE INTO configuracion VALUES ('demo_catalogo_cleveland')").rowcount:
                return

            sala_libre = sql.execute("SELECT 1 FROM lotes WHERE estado = 'abierta'").fetchone() is None
            for indice, ficha in enumerate(ejemplos):
                datos = NuevoLote(
                    titulo=ficha.titulo, descripcion=ficha.descripcion,
                    base=100 if indice == 0 else 80, incremento=10,
                )
                self.insertar(sql, datos, imagen_catalogo=ficha.imagen, fuente=ficha.fuente,
                              estado="abierta" if indice == 0 and sala_libre else "borrador")

    @staticmethod
    def por_id(sql: sqlite3.Connection, lote_id: int) -> Lote:
        fila = sql.execute(LECTURA + " WHERE l.id = ?", (lote_id,)).fetchone()
        if fila is None:
            raise ErrorSubasta("LOTE_INEXISTENTE", "El lote indicado no existe.", 404)
        return resumir(fila)

    @staticmethod
    def saldo_actual(sql: sqlite3.Connection, usuario: str) -> int:
        fila = sql.execute("SELECT saldo FROM cuentas WHERE usuario = ?", (usuario,)).fetchone()
        if fila is None:
            raise ErrorSubasta("CUENTA_INEXISTENTE", "El postor indicado no tiene una cuenta.", 404)
        return fila["saldo"]

    @staticmethod
    def exigir_abierto(lote: Lote) -> None:
        if lote.estado != "abierta":
            raise ErrorSubasta("LOTE_NO_ABIERTO", "El lote debe estar abierto para realizar esta operación.")

    def listar(self) -> list[Lote]:
        with self.tracer.start_as_current_span("sqlite.listar_lotes"), self.conexion() as sql:
            return [resumir(fila) for fila in sql.execute(LECTURA + " ORDER BY l.id DESC")]

    def detalle(self, lote_id: int) -> Detalle:
        with self.tracer.start_as_current_span("sqlite.leer_lote"), self.transaccion(escritura=False) as sql:
            lote = self.por_id(sql, lote_id)
            filas = sql.execute("SELECT id, postor, monto, fecha FROM pujas WHERE lote_id = ? ORDER BY id DESC", (lote_id,))
            return Detalle(**lote.model_dump(), historial=[Puja(**dict(fila)) for fila in filas])

    def saldo(self, usuario: str) -> int:
        with self.conexion() as sql:
            return self.saldo_actual(sql, usuario)

    def foto(self, lote_id: int) -> bytes:
        with self.conexion() as sql:
            fila = sql.execute("SELECT contenido FROM fotos WHERE lote_id = ?", (lote_id,)).fetchone()
            if fila is None:
                raise ErrorSubasta("FOTO_INEXISTENTE", "La fotografía indicada no existe.", 404)
            return fila["contenido"]

    @staticmethod
    def insertar(
        sql: sqlite3.Connection, datos: NuevoLote, *, imagen_catalogo: str | None, fuente: str | None,
        estado: str = "borrador",
    ) -> int:
        cursor = sql.execute(
            """INSERT INTO lotes(titulo, descripcion, base, incremento, precio, imagen_catalogo, fuente, estado)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (datos.titulo, datos.descripcion, datos.base, datos.incremento, datos.base, imagen_catalogo, fuente, estado),
        )
        return cursor.lastrowid

    def registrar(
        self, datos: NuevoLote, *, foto: bytes | None = None,
        imagen_catalogo: str | None = None, fuente: str | None = None,
    ) -> Lote:
        with self.tracer.start_as_current_span("sqlite.registrar_lote"), self.transaccion() as sql:
            lote_id = self.insertar(sql, datos, imagen_catalogo=imagen_catalogo, fuente=fuente)
            if foto is not None:
                sql.execute("INSERT INTO fotos(lote_id, contenido) VALUES (?, ?)", (lote_id, foto))
            return self.por_id(sql, lote_id)

    def abrir(self, lote_id: int) -> Lote:
        with self.tracer.start_as_current_span("sqlite.abrir_lote"), self.transaccion() as sql:
            lote = self.por_id(sql, lote_id)
            if lote.estado != "borrador":
                raise ErrorSubasta("LOTE_NO_BORRADOR", "Solo se puede abrir un lote en borrador.")
            if sql.execute("SELECT 1 FROM lotes WHERE estado = 'abierta'").fetchone():
                raise ErrorSubasta("OTRA_SUBASTA_ACTIVA", "Cierra el lote abierto antes de iniciar otro.")
            sql.execute("UPDATE lotes SET estado = 'abierta' WHERE id = ?", (lote_id,))
            return self.por_id(sql, lote_id)

    def pujar(self, lote_id: int, usuario: str, monto: int, *, simular_fallo: bool = False) -> Lote:
        with self.tracer.start_as_current_span("sqlite.registrar_puja", attributes={"lote.id": lote_id}) as span:
            # ACID: la lectura del mínimo y del saldo sucede después de tomar el bloqueo de escritura.
            with self.transaccion() as sql:
                lote = self.por_id(sql, lote_id)
                self.exigir_abierto(lote)
                saldo = self.saldo_actual(sql, usuario)
                for regla in self.reglas:
                    regla.validar(monto, lote.minimo, saldo)
                sql.execute("INSERT INTO pujas(lote_id, postor, monto) VALUES (?, ?, ?)", (lote_id, usuario, monto))
                span.add_event("puja_insertada")
                if simular_fallo:
                    raise ErrorSubasta("FALLO_SIMULADO", "Fallo de demostración antes de actualizar el liderazgo.", 500)

                sql.execute("UPDATE lotes SET precio = ?, ganador = ? WHERE id = ?", (monto, usuario, lote_id))
                actualizado = self.por_id(sql, lote_id)
            span.add_event("transaccion_confirmada")
            return actualizado

    def cerrar(self, lote_id: int) -> Lote:
        with self.tracer.start_as_current_span("sqlite.liquidar_lote"), self.transaccion() as sql:
            lote = self.por_id(sql, lote_id)
            self.exigir_abierto(lote)
            if lote.lider is not None:
                debitado = sql.execute(
                    "UPDATE cuentas SET saldo = saldo - ? WHERE usuario = ? AND saldo >= ?",
                    (lote.precio, lote.lider, lote.precio),
                )
                if not debitado.rowcount:
                    raise ErrorSubasta("SALDO_CAMBIO", "El postor ganador no tiene saldo suficiente para liquidar el lote.")
                sql.execute("INSERT INTO liquidaciones VALUES (?, ?, ?)", (lote_id, lote.lider, lote.precio))
            sql.execute("UPDATE lotes SET estado = 'cerrada' WHERE id = ?", (lote_id,))
            return self.por_id(sql, lote_id)
