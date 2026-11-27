"""Crea la base de datos de laboratorio con DATOS FICTICIOS.
Uso: python init_db.py   (borra y vuelve a crear clinica.db)"""
import os
import sqlite3
from werkzeug.security import generate_password_hash

RUTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "clinica.db")
if os.path.exists(RUTA):
    os.remove(RUTA)

db = sqlite3.connect(RUTA)
db.executescript("""
CREATE TABLE usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    correo TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    rol TEXT NOT NULL CHECK (rol IN ('administrador','medico','recepcion')),
    activo INTEGER DEFAULT 1
);
CREATE TABLE medicos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL, especialidad TEXT NOT NULL, correo TEXT
);
CREATE TABLE pacientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL, fecha_nacimiento TEXT, telefono TEXT, correo TEXT
);
CREATE TABLE citas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paciente_id INTEGER NOT NULL, medico_id INTEGER NOT NULL,
    fecha TEXT NOT NULL, motivo TEXT, estado TEXT DEFAULT 'pendiente'
);
CREATE TABLE expedientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paciente_id INTEGER NOT NULL, medico_id INTEGER NOT NULL,
    descripcion TEXT NOT NULL, fecha TEXT NOT NULL
);
CREATE TABLE bitacora (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    evento TEXT NOT NULL, usuario_id INTEGER, correo TEXT, ip TEXT, detalle TEXT
);
""")

usuarios = [
    ("Administrador Principal", "admin@clinica.com", "AdminClinica2026!", "administrador"),
    ("Dr. Carlos Ramirez", "medico@clinica.com", "MedicoClinica2026!", "medico"),
    ("Ana Martinez", "recepcion@clinica.com", "RecepcionClinica2026!", "recepcion"),
]
for n, c, p, r in usuarios:
    db.execute("INSERT INTO usuarios (nombre, correo, password, rol) VALUES (?,?,?,?)",
               (n, c, generate_password_hash(p), r))

medicos = [
    ("Dr. Carlos Ramirez", "Medicina general", "medico@clinica.com"),
    ("Dra. Ana Ríos", "Medicina general", "ana.rios@clinica.com"),
    ("Dr. Luis Montes", "Pediatría", "luis.montes@clinica.com"),
    ("Dra. Sofía Cantú", "Medicina general", "sofia.cantu@clinica.com"),
    ("Q.F.B. Jorge Peña", "Laboratorio clínico", "jorge.pena@clinica.com"),
]
db.executemany("INSERT INTO medicos (nombre, especialidad, correo) VALUES (?,?,?)", medicos)

pacientes = [
    ("Paciente Uno", "1980-03-14", "81 0000 0001", "paciente1@ejemplo.com"),
    ("Paciente Dos", "2018-07-02", "81 0000 0002", "paciente2@ejemplo.com"),
    ("Paciente Tres", "1992-11-25", "81 0000 0003", "paciente3@ejemplo.com"),
    ("Paciente Cuatro", "1975-01-30", "81 0000 0004", "paciente4@ejemplo.com"),
]
db.executemany("INSERT INTO pacientes (nombre, fecha_nacimiento, telefono, correo) VALUES (?,?,?,?)", pacientes)

# medico 1 = Carlos, 2 = Ana, 3 = Luis
citas = [
    (1, 1, "2026-12-02 09:00", "Control de hipertensión", "confirmada"),
    (3, 1, "2026-12-02 12:00", "Revisión de alergia a penicilina", "pendiente"),
    (4, 1, "2026-12-03 10:00", "Dolor lumbar", "pendiente"),
    (2, 3, "2026-12-02 10:30", "Control de niño sano", "confirmada"),
    (1, 2, "2026-12-04 11:00", "Resultados de laboratorio", "pendiente"),
    (4, 2, "2026-12-05 09:00", "Seguimiento", "cancelada"),
]
db.executemany("INSERT INTO citas (paciente_id, medico_id, fecha, motivo, estado) VALUES (?,?,?,?,?)", citas)

notas = [
    (1, 1, "Hipertensión controlada. Se mantiene tratamiento actual.", "2026-11-20"),
    (3, 1, "Alergia a penicilina documentada. Evitar betalactámicos.", "2026-11-22"),
    (2, 3, "Control de niño sano sin hallazgos. Esquema de vacunación al día.", "2026-11-25"),
]
db.executemany("INSERT INTO expedientes (paciente_id, medico_id, descripcion, fecha) VALUES (?,?,?,?)", notas)

db.commit()
db.close()
print("Base de datos creada:", RUTA)
