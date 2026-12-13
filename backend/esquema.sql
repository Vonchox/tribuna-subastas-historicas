BEGIN IMMEDIATE;

CREATE TABLE IF NOT EXISTS cuentas (
    usuario TEXT PRIMARY KEY,
    nombre TEXT NOT NULL,
    saldo INTEGER NOT NULL CHECK (saldo >= 0)
) STRICT;

CREATE TABLE IF NOT EXISTS lotes (
    id INTEGER PRIMARY KEY,
    titulo TEXT NOT NULL,
    descripcion TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'borrador' CHECK (estado IN ('borrador', 'abierta', 'cerrada')),
    base INTEGER NOT NULL CHECK (base > 0),
    incremento INTEGER NOT NULL CHECK (incremento > 0),
    precio INTEGER NOT NULL,
    ganador TEXT REFERENCES cuentas(usuario),
    imagen_catalogo TEXT,
    fuente TEXT,
    CHECK ((ganador IS NULL AND precio = base) OR (ganador IS NOT NULL AND precio >= base + incremento))
) STRICT;

CREATE UNIQUE INDEX IF NOT EXISTS un_lote_abierto ON lotes(estado) WHERE estado = 'abierta';

CREATE TABLE IF NOT EXISTS fotos (
    lote_id INTEGER PRIMARY KEY REFERENCES lotes(id),
    contenido BLOB NOT NULL
) STRICT;

CREATE TABLE IF NOT EXISTS pujas (
    id INTEGER PRIMARY KEY,
    lote_id INTEGER NOT NULL REFERENCES lotes(id),
    postor TEXT NOT NULL REFERENCES cuentas(usuario),
    monto INTEGER NOT NULL CHECK (monto > 0),
    fecha TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE(lote_id, monto)
) STRICT;

CREATE TABLE IF NOT EXISTS liquidaciones (
    lote_id INTEGER PRIMARY KEY REFERENCES lotes(id),
    postor TEXT NOT NULL REFERENCES cuentas(usuario),
    monto INTEGER NOT NULL CHECK (monto > 0)
) STRICT;

CREATE TABLE IF NOT EXISTS configuracion (clave TEXT PRIMARY KEY) STRICT;

COMMIT;
