from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


Estado = Literal["borrador", "abierta", "cerrada"]
Rol = Literal["postor", "moderador"]
Credito = Annotated[int, Field(ge=1, le=100_000)]
Titulo = Annotated[str, Field(min_length=3, max_length=100)]
Descripcion = Annotated[str, Field(min_length=8, max_length=500)]
Id = Annotated[int, Field(gt=0, le=9_223_372_036_854_775_807)]


class Entrada(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class Condiciones(Entrada):
    base: Credito
    incremento: Credito


class NuevoLote(Condiciones):
    titulo: Titulo
    descripcion: Descripcion


class Importacion(Condiciones):
    ficha_id: Id


class Oferta(Entrada):
    monto: Annotated[int, Field(strict=True, ge=1, le=100_000)]


class Lote(BaseModel):
    id: int
    titulo: str
    descripcion: str
    base: int
    incremento: int
    precio: int
    minimo: int
    lider: str | None
    estado: Estado
    imagen: str
    fuente: str | None
    total_pujas: int


class Puja(BaseModel):
    id: int
    postor: str
    monto: int
    fecha: str


class Detalle(Lote):
    historial: list[Puja]


class Perfil(BaseModel):
    usuario: str
    nombre: str
    rol: Rol
    saldo: int | None = None


class Token(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class FichaCatalogo(BaseModel):
    id: int
    titulo: Titulo
    historia: str
    procedencia: str
    fecha: str
    fuente: str

    @property
    def imagen(self) -> str:
        return f"/estaticos/imagenes/cleveland/{self.id}.jpg"

    @property
    def descripcion(self) -> str:
        return f"{self.fecha} · {self.procedencia}. {self.historia}"
