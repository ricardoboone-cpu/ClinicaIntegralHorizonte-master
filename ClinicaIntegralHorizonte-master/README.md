# Clínica Integral Horizonte — Laboratorio de seguridad (Python + Flask)

Proyecto final de **Ciberseguridad** del *Equipo de programación médica*
(Ricardo Boone, Gael Gaytan y Jesus Manuel).

> **Esta aplicación es un laboratorio de seguridad.** Úsala solo en tu propio equipo, con
> datos ficticios. No la publiques en internet ni la conectes a una red real.

Sitio web de una clínica ficticia (inicio, servicios, médicos, citas, contacto y portal del
personal) servido por Flask. El diseño está en `frontend/` y la lógica en `app.py`.
Se usó para evaluar tres vulnerabilidades de aplicación (SQL Injection, XSS e IDOR/BOLA),
corregirlas, validar las correcciones y fortalecer a la organización (firewall, respaldos
cifrados y respuesta a incidentes).

## Estado del código

**Las tres vulnerabilidades están corregidas en la versión actual.** La versión vulnerable
(el "antes" de las pruebas) está guardada en Git con la etiqueta `vulnerable`:

```
git checkout vulnerable     # ver el estado vulnerable
git checkout master         # volver a la versión corregida (o main, según tu rama)
```

Haz las pruebas del "antes" solo en tu equipo y con datos ficticios.

## Requisitos

- Python 3.10 o superior (se probó con Python 3.14).
- Dependencias: `Flask` y `cryptography` (esta última la usan los respaldos cifrados).

## Instalación y ejecución (Windows PowerShell)

```
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
python init_db.py
python app.py
```

Abre `http://127.0.0.1:5000` (portal del personal: `http://127.0.0.1:5000/portal.html`).
Deja esa ventana abierta mientras pruebas; `Ctrl+C` apaga el servidor.

- macOS/Linux: `source venv/bin/activate` y `python3`.
- Si PowerShell bloquea el activado: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.
- `init_db.py` crea `clinica.db` con datos ficticios. Si quieres empezar de cero, bórrala y
  vuelve a ejecutarlo.
- La aplicación solo escucha en `127.0.0.1` (`app.run(host="127.0.0.1", port=5000)`).
- `SECRET_KEY` tiene un valor por defecto solo para laboratorio. En cualquier otro uso,
  defínela por variable de entorno: `$env:SECRET_KEY = "valor-largo-y-aleatorio"`.

## Cuentas de prueba (ficticias)

| Rol | Correo | Contraseña |
|---|---|---|
| Recepción | recepcion@clinica.com | RecepcionClinica2026! |
| Médico (Dr. Carlos Ramírez) | medico@clinica.com | MedicoClinica2026! |
| Administrador | admin@clinica.com | AdminClinica2026! |

## Endpoints

| Endpoint | Acceso |
|---|---|
| `GET /api/health`, `GET /api/medicos` | Público |
| `POST /api/citas/solicitud` | Público (formulario de citas) |
| `POST /api/login`, `POST /api/logout`, `GET /api/perfil` | Sesión |
| `GET /api/citas`, `PATCH /api/citas/<id>` | Recepción, médico, administrador (PATCH: recepción y administrador) |
| `GET /api/expedientes` | Médico (solo los suyos) |
| `GET /api/pacientes/buscar?nombre=` | Recepción, médico, administrador |
| `GET /resultados?nombre=` y buscador del portal | Sesión |
| `GET /api/pacientes/<id>` | Médico (solo pacientes con los que tiene relación) |
| `GET /api/admin/usuarios`, `PATCH /api/admin/usuarios/<id>`, `GET /api/admin/bitacora` | Administrador |

## Vulnerabilidades evaluadas

| # | Vulnerabilidad | Dónde | Corrección |
|---|---|---|---|
| 1 | SQL Injection | `buscar_pacientes` en `app.py` | Consulta parametrizada (`?`) y límite de 100 caracteres |
| 2 | XSS (reflejado y basado en DOM) | `resultados` en `app.py` y buscador en `frontend/js/portal.js` | Sin `Markup()`, `textContent` en lugar de `innerHTML` y cabecera `Content-Security-Policy` |
| 3 | IDOR / BOLA | `detalle_paciente` en `app.py` | Autorización por objeto: un `JOIN` exige que el médico en sesión tenga relación con el paciente; si no, 403 y evento `acceso_denegado` |

### Cómo repetir las pruebas

Inicia sesión en el portal y usa la cuenta indicada. En la versión **corregida**, ninguna de
estas pruebas debe alterar la consulta, ejecutar código ni devolver datos ajenos.

| Prueba | Cuenta | Qué hacer | Resultado esperado (corregida) |
|---|---|---|---|
| SQL Injection | Recepción | En el buscador de pacientes: `'`, `zzz' OR 1=1--` y `zzz' UNION SELECT id, correo, password, rol FROM usuarios--` | Lista vacía y sin errores; la búsqueda `Uno` devuelve a «Paciente Uno» |
| XSS | Recepción | En el buscador: `<img src=x onerror="alert('XSS')">`; y abrir `/resultados?nombre=<img src=x onerror=alert(1)>` | El texto se muestra tal cual, sin alerta |
| IDOR/BOLA | Médico | En la consola del navegador: `fetch("/api/pacientes/1")` y `fetch("/api/pacientes/2")` | Paciente 1: 200. Paciente 2: 403 «No tienes permisos para ver este paciente.» |

Además se analizó la aplicación con **OWASP ZAP** (Exploración Manual con sesión iniciada y
escaneo activo sobre `GET /api/pacientes/buscar`). Antes de la corrección ZAP reportó
Inyección SQL; después ya no.

## Registros (logs)

Los eventos se guardan en tres lugares: la consola, `logs/app.log` y la tabla `bitacora`
(el administrador la ve en el portal).

| Evento | Cuándo se registra |
|---|---|
| `login_ok`, `login_fallido`, `logout` | Inicio de sesión correcto, fallido y cierre de sesión |
| `limite_excedido` | Más de 10 intentos fallidos de inicio de sesión en 15 minutos (429) |
| `acceso_sin_sesion` | Llamada a un endpoint protegido sin sesión (401) |
| `acceso_denegado` | Usuario autenticado que usa una función que su rol o su relación con el recurso no permite (403) |
| `entrada_invalida` | Búsqueda de pacientes de más de 100 caracteres (400) |
| `entrada_sospechosa` | Caracteres de HTML o patrones de XSS en `/resultados` (se guardan los primeros 80 caracteres) |
| `sesion_revocada` | Una cuenta desactivada intenta seguir usando su sesión |
| `cita_*`, `usuario_activado`, `usuario_desactivado` | Acciones administrativas |

Los saltos de línea de lo que escribe el usuario se limpian antes de escribir en el log,
para que nadie pueda falsificar líneas. Los logs no guardan contraseñas.
Un fragmento de ejemplo está en `evidencias/parte2-registros.txt`.

## Mejora de seguridad de red: regla de firewall (Windows)

La aplicación ya solo escucha en `127.0.0.1`. Como segunda capa independiente del código, se
crea una regla del Firewall de Windows que bloquea el tráfico entrante al puerto 5000.
Ejecútalo en **PowerShell como administrador**:

```
New-NetFirewallRule -DisplayName "Horizonte - Bloquear acceso remoto Flask" `
  -Direction Inbound -Protocol TCP -LocalPort 5000 `
  -RemoteAddress Internet,Intranet -Action Block -Profile Any
```

Comprobar, desactivar, activar o eliminar la regla:

```
Get-NetFirewallRule -DisplayName "Horizonte - Bloquear acceso remoto Flask"
Disable-NetFirewallRule -DisplayName "Horizonte - Bloquear acceso remoto Flask"
Enable-NetFirewallRule  -DisplayName "Horizonte - Bloquear acceso remoto Flask"
Remove-NetFirewallRule  -DisplayName "Horizonte - Bloquear acceso remoto Flask"
```

**Limitación de la prueba:** escanear con Nmap la propia IP desde el mismo equipo
(`nmap -sV -p 5000 <IP_local>`) no es una validación confiable del firewall, porque Windows
suele tratar ese tráfico como local. Para validarla de verdad hace falta probar desde otro
equipo de la misma red (con `host="0.0.0.0"` temporalmente, solo para la prueba, y volviendo
después a `127.0.0.1`).

## Respaldos cifrados y restauración

`respaldo.py` copia la base con la API de respaldo de SQLite, la cifra con **AES-256-GCM**
(clave derivada con scrypt) y registra el **SHA-256** en `respaldos/manifiesto.jsonl`.
`restaurar.py` descifra a un archivo nuevo, verifica el SHA-256 contra el manifiesto y cuenta
los registros por tabla; no sobrescribe la base en uso.

La frase de cifrado va **solo** en una variable de entorno (mínimo 16 caracteres). No la
escribas en el código ni la subas al repositorio:

```
$env:BACKUP_PASSPHRASE = "una-frase-larga-de-laboratorio"
python respaldo.py
python restaurar.py respaldos\clinica_AAAAMMDD_HHMMSS.db.enc
```

La restauración debe mostrar `Integridad: OK (el SHA-256 coincide con el manifiesto)`.
Con una frase incorrecta o un archivo alterado, el descifrado falla.

## Pruebas automatizadas

```
python -m unittest test_xss_logs.py
```

Comprueban que `/resultados` devuelve el texto escapado, que se registra `entrada_sospechosa`
y que una búsqueda de más de 100 caracteres se rechaza con 400 y genera `entrada_invalida`.

## Estructura del repositorio

| Ruta | Contenido |
|---|---|
| `app.py` | Aplicación Flask: rutas, roles, límite de intentos, bitácora y cabeceras |
| `init_db.py` | Crea `clinica.db` con datos ficticios |
| `cripto.py`, `respaldo.py`, `restaurar.py` | Respaldos cifrados y restauración con verificación |
| `frontend/`, `templates/` | Sitio web y plantilla de resultados |
| `test_xss_logs.py` | Pruebas automatizadas |
| `evidencias/` | Evidencias de registros |
| `logs/`, `respaldos/` | Salida de la aplicación y de los respaldos (se generan al usar el proyecto) |

## Qué no se publica

`.gitignore` excluye el entorno virtual, las bases de datos (`*.db`), `logs/*.log` y `.env`.
No subas credenciales, la frase `BACKUP_PASSPHRASE`, datos personales reales ni información
sensible. Todas las cuentas y datos de este proyecto son ficticios.

## Limitaciones conocidas

- La regla de firewall no pudo validarse desde un segundo equipo.
- Los intentos de inyección SQL corregidos no generan evento (solo se registran las entradas
  demasiado largas); `entrada_sospechosa` solo se aplica a `/resultados`.
- No se probó de extremo a extremo el XSS almacenado desde el formulario de citas.
- La bitácora vive en la misma base de datos que la aplicación y no hay alertas automáticas.
- El laboratorio usa HTTP y el servidor de desarrollo de Flask; MFA y la segmentación de red
  quedaron como propuesta.
