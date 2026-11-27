import os, sys, json, hashlib, sqlite3
from datetime import datetime, timezone
from cripto import cifrar

RUTA_DB = "clinica.db"
DESTINO = os.environ.get("BACKUP_DIR", "respaldos")
FRASE = os.environ.get("BACKUP_PASSPHRASE")

if not FRASE or len(FRASE) < 16:
    print("Falta BACKUP_PASSPHRASE (minimo 16 caracteres) en las variables de entorno.", file=sys.stderr)
    sys.exit(1)

os.makedirs(DESTINO, exist_ok=True)
sello = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
temporal = os.path.join(DESTINO, f"_temp_{sello}.db")
nombre = f"clinica_{sello}.db.enc"

# Copia consistente de la base SQLite (usa la API de respaldo, no una copia de archivo cruda)
origen = sqlite3.connect(RUTA_DB)
destino_tmp = sqlite3.connect(temporal)
with destino_tmp:
    origen.backup(destino_tmp)
origen.close()
destino_tmp.close()

with open(temporal, "rb") as fh:
    original = fh.read()
sha256 = hashlib.sha256(original).hexdigest()

with open(os.path.join(DESTINO, nombre), "wb") as fh:
    fh.write(cifrar(original, FRASE))

with open(os.path.join(DESTINO, "manifiesto.jsonl"), "a", encoding="utf-8") as fh:
    fh.write(json.dumps({
        "archivo": nombre,
        "fecha": datetime.now(timezone.utc).isoformat(),
        "bytes": len(original),
        "sha256": sha256,
    }) + "\n")

os.remove(temporal)  # no se deja copia sin cifrar
print("Respaldo cifrado creado:", os.path.join(DESTINO, nombre))
print("SHA-256 del respaldo sin cifrar:", sha256)