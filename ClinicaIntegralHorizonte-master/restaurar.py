import os, sys, json, hashlib, sqlite3
from cripto import descifrar

if len(sys.argv) < 2:
    print("Uso: python restaurar.py <archivo.db.enc>", file=sys.stderr)
    sys.exit(1)

entrada = sys.argv[1]
FRASE = os.environ.get("BACKUP_PASSPHRASE")
if not FRASE:
    print("Falta BACKUP_PASSPHRASE.", file=sys.stderr)
    sys.exit(1)

with open(entrada, "rb") as fh:
    cifrado = fh.read()

try:
    datos = descifrar(cifrado, FRASE)
except ValueError as e:
    print("ERROR:", e, file=sys.stderr)
    sys.exit(1)

sha256 = hashlib.sha256(datos).hexdigest()
carpeta = os.path.dirname(os.path.abspath(entrada))
salida = os.path.join(carpeta, "restaurado_" + os.path.basename(entrada)[:-4])  # quita ".enc"

with open(salida, "wb") as fh:
    fh.write(datos)
print("Archivo restaurado en:", salida)

manifiesto = os.path.join(carpeta, "manifiesto.jsonl")
if os.path.exists(manifiesto):
    registro = None
    with open(manifiesto, "r", encoding="utf-8") as fh:
        for linea in fh:
            r = json.loads(linea)
            if r["archivo"] == os.path.basename(entrada):
                registro = r
    if registro:
        print("Integridad: OK (el SHA-256 coincide con el manifiesto)" if registro["sha256"] == sha256
              else "Integridad: FALLO (el SHA-256 no coincide)")
    else:
        print("Integridad: el archivo no figura en el manifiesto")

bd = sqlite3.connect(salida)
for tabla in ["usuarios", "pacientes", "medicos", "citas", "expedientes", "bitacora"]:
    n = bd.execute(f"SELECT COUNT(*) FROM {tabla}").fetchone()[0]
    print(f"  {tabla}: {n} registros")
bd.close()