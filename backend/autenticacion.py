import os
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer
from pwdlib import PasswordHash

from backend.base_datos import POSTORES
from backend.modelos import Perfil, Token


bearer = OAuth2PasswordBearer(tokenUrl="token")


def sin_credenciales() -> HTTPException:
    return HTTPException(401, "Credenciales ausentes o inválidas.", headers={"WWW-Authenticate": "Bearer"})


class Autenticacion:
    def __init__(self, demo: bool):
        clave = os.getenv("SUBASTA_CLAVE_JWT")
        self.perfiles = {usuario: Perfil(usuario=usuario, nombre=nombre, rol="postor") for usuario, nombre in POSTORES.items()}
        self.perfiles["moderador"] = Perfil(usuario="moderador", nombre="Moderación", rol="moderador")
        credenciales = {usuario: os.getenv(f"SUBASTA_CLAVE_{usuario.upper()}") for usuario in self.perfiles}
        if not demo and (not clave or len(clave) < 32 or not all(credenciales.values())):
            raise RuntimeError("Configura SUBASTA_CLAVE_JWT y las claves del moderador y de los dos postores.")
        self.cuentas_demo = tuple(usuario for usuario, ingreso in credenciales.items() if demo and not ingreso)
        self.clave = clave or secrets.token_urlsafe(48)
        self.hash = PasswordHash.recommended()
        self.claves = {usuario: self.hash.hash(ingreso or f"{usuario}-demo") for usuario, ingreso in credenciales.items()}
        self.hash_auxiliar = self.hash.hash(secrets.token_urlsafe())

    def iniciar_sesion(self, usuario: str, clave: str) -> Token:
        valido = self.hash.verify(clave, self.claves.get(usuario, self.hash_auxiliar))
        if not valido or usuario not in self.perfiles:
            raise sin_credenciales()
        ahora = datetime.now(UTC)
        token = jwt.encode(
            {"sub": usuario, "iat": ahora, "exp": ahora + timedelta(hours=1)}, self.clave, algorithm="HS256",
        )
        return Token(access_token=token)

    def identificar(self, token: str) -> Perfil:
        try:
            datos = jwt.decode(token, self.clave, algorithms=["HS256"], options={"require": ["sub", "iat", "exp"]})
            return self.perfiles[datos["sub"]]
        except (jwt.InvalidTokenError, KeyError):
            raise sin_credenciales() from None


def usuario_actual(request: Request, token: Annotated[str, Depends(bearer)]) -> Perfil:
    return request.app.state.autenticacion.identificar(token)


Usuario = Annotated[Perfil, Depends(usuario_actual)]


def exigir_moderador(perfil: Usuario) -> Perfil:
    if perfil.rol != "moderador":
        raise HTTPException(403, "Solo moderación puede gestionar los lotes.")
    return perfil


def exigir_postor(perfil: Usuario) -> Perfil:
    if perfil.rol != "postor":
        raise HTTPException(403, "Inicia sesión como postor para hacer una oferta.")
    return perfil


Moderador = Annotated[Perfil, Depends(exigir_moderador)]
Postor = Annotated[Perfil, Depends(exigir_postor)]
