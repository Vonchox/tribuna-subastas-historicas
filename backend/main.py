import os
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Path as Ruta, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import ValidationError

from backend.autenticacion import Autenticacion, Moderador, Postor, Usuario
from backend.base_datos import Repositorio
from backend.catalogo import CatalogoCleveland
from backend.dominio import ErrorSubasta, ImporteMinimo, SaldoDisponible, importar_lote
from backend.imagenes import MAX_BYTES, preparar_foto
from backend.modelos import Detalle, Importacion, Lote, NuevoLote, Oferta, Perfil, Token
from backend.telemetria import Telemetria, instalar_telemetria


IdRuta = Annotated[int, Ruta(gt=0, le=9_223_372_036_854_775_807)]


@asynccontextmanager
async def ciclo(app: FastAPI):
    demo = os.getenv("SUBASTA_DEMO") == "1"
    app.state.autenticacion = Autenticacion(demo)
    telemetria = Telemetria()
    try:
        catalogo = CatalogoCleveland(telemetria.tracer)
        repo = Repositorio(Path(os.getenv("SUBASTA_DB", "datos/subasta.db")), telemetria.tracer, (ImporteMinimo(), SaldoDisponible()))
        repo.iniciar(tuple(catalogo.fichas.values()) if demo else ())
        app.state.repo = repo
        app.state.catalogo = catalogo
        app.state.telemetria = telemetria
        app.state.demo = demo
        yield
    finally:
        telemetria.cerrar()


app = FastAPI(title="Tribuna | Subasta de objetos con historia", version="1.0.0", lifespan=ciclo)
instalar_telemetria(app)


def repositorio(request: Request) -> Repositorio:
    return request.app.state.repo


Repo = Annotated[Repositorio, Depends(repositorio)]


@app.exception_handler(ErrorSubasta)
async def error_subasta(request: Request, error: ErrorSubasta) -> JSONResponse:
    request.state.codigo_error = error.codigo
    return JSONResponse({"codigo": error.codigo, "detail": str(error), **error.datos}, status_code=error.http)


@app.exception_handler(sqlite3.Error)
async def error_persistencia(request: Request, error: sqlite3.Error) -> JSONResponse:
    ocupada = (getattr(error, "sqlite_errorcode", 0) & 0xFF) == sqlite3.SQLITE_BUSY
    request.state.codigo_error = "BASE_OCUPADA" if ocupada else "ERROR_PERSISTENCIA"
    detalle = "La sala está ocupada. Intenta nuevamente." if ocupada else "No se pudo guardar la operación."
    return JSONResponse({"codigo": request.state.codigo_error, "detail": detalle}, status_code=503 if ocupada else 500)


@app.get("/health", tags=["Sistema"])
def salud(repo: Repo) -> dict[str, str]:
    with repo.conexion() as sql:
        sql.execute("SELECT id FROM lotes LIMIT 1").fetchone()
    return {"estado": "ok"}


@app.post("/token", tags=["Autenticación"])
def login(request: Request, response: Response, datos: Annotated[OAuth2PasswordRequestForm, Depends()]) -> Token:
    response.headers["Cache-Control"] = "no-store"
    return request.app.state.autenticacion.iniciar_sesion(datos.username, datos.password)


@app.get("/api/acceso", tags=["Autenticación"])
def opciones_acceso(request: Request, response: Response) -> dict[str, tuple[str, ...]]:
    response.headers["Cache-Control"] = "no-store"
    return {"cuentas_demo": request.app.state.autenticacion.cuentas_demo}


@app.get("/api/perfil", tags=["Autenticación"])
def perfil(usuario: Usuario, repo: Repo) -> Perfil:
    return usuario.model_copy(update={"saldo": repo.saldo(usuario.usuario)}) if usuario.rol == "postor" else usuario


@app.get("/api/lotes", tags=["Sala"])
def lotes(repo: Repo) -> list[Lote]:
    return repo.listar()


@app.get("/api/lotes/{lote_id}", tags=["Sala"])
def detalle(lote_id: IdRuta, repo: Repo) -> Detalle:
    return repo.detalle(lote_id)


@app.get("/api/lotes/{lote_id}/foto", tags=["Sala"])
def foto(lote_id: IdRuta, repo: Repo) -> Response:
    return Response(repo.foto(lote_id), media_type="image/jpeg", headers={"Cache-Control": "public, max-age=3600"})


@app.post("/api/lotes/{lote_id}/pujas", status_code=201, tags=["Sala"])
def pujar(
    lote_id: IdRuta, oferta: Oferta, usuario: Postor, repo: Repo, request: Request,
    fallo: Annotated[bool, Header(alias="X-Demo-Fallar")] = False,
) -> Lote:
    if fallo and not request.app.state.demo:
        raise HTTPException(403, "La simulación requiere el modo de demostración.")
    return repo.pujar(lote_id, usuario.usuario, oferta.monto, simular_fallo=fallo)


@app.get("/api/catalogo", tags=["Moderación"])
def catalogo(request: Request, usuario: Moderador, actualizar: bool = False) -> dict:
    return request.app.state.catalogo.listar(actualizar=actualizar)


@app.post("/api/lotes/catalogo", status_code=201, tags=["Moderación"])
def importar(entrada: Importacion, request: Request, usuario: Moderador, repo: Repo) -> Lote:
    return importar_lote(request.app.state.catalogo, repo, entrada)


@app.post("/api/lotes/manual", status_code=201, tags=["Moderación"])
def registrar_manual(
    usuario: Moderador, repo: Repo, foto: Annotated[UploadFile, File()],
    titulo: Annotated[str, Form(max_length=100)], descripcion: Annotated[str, Form(max_length=500)],
    base: Annotated[int, Form(ge=1, le=100_000)], incremento: Annotated[int, Form(ge=1, le=100_000)],
) -> Lote:
    try:
        datos = NuevoLote(titulo=titulo, descripcion=descripcion, base=base, incremento=incremento)
    except ValidationError:
        raise HTTPException(422, "Indica un título de al menos 3 caracteres y una descripción de al menos 8.") from None
    return repo.registrar(datos, foto=preparar_foto(foto.file.read(MAX_BYTES + 1)))


@app.post("/api/lotes/{lote_id}/abrir", tags=["Moderación"])
def abrir(lote_id: IdRuta, usuario: Moderador, repo: Repo) -> Lote:
    return repo.abrir(lote_id)


@app.post("/api/lotes/{lote_id}/cerrar", tags=["Moderación"])
def cerrar(lote_id: IdRuta, usuario: Moderador, repo: Repo) -> Lote:
    return repo.cerrar(lote_id)
