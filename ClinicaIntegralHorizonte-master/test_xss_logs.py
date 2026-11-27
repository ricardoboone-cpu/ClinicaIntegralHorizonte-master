import os
import sqlite3
import tempfile
import unittest
from contextlib import closing

import app as clinica


class XssAndLogsTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test.db")
        self.original_db_path = clinica.RUTA_DB
        self.original_testing = clinica.app.config["TESTING"]
        clinica.RUTA_DB = self.db_path
        with closing(sqlite3.connect(self.db_path)) as conexion:
            conexion.executescript("""
                CREATE TABLE usuarios (
                    id INTEGER PRIMARY KEY,
                    rol TEXT NOT NULL,
                    activo INTEGER NOT NULL
                );
                CREATE TABLE pacientes (
                    id INTEGER PRIMARY KEY,
                    nombre TEXT,
                    telefono TEXT,
                    correo TEXT
                );
                CREATE TABLE bitacora (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    fecha TEXT DEFAULT CURRENT_TIMESTAMP,
                    evento TEXT NOT NULL,
                    usuario_id INTEGER,
                    correo TEXT,
                    ip TEXT,
                    detalle TEXT
                );
                INSERT INTO usuarios (id, rol, activo) VALUES (1, 'recepcion', 1);
            """)
        clinica.app.config.update(TESTING=True)
        self.client = clinica.app.test_client()
        with self.client.session_transaction() as sesion:
            sesion["usuario"] = {
                "id": 1,
                "nombre": "Prueba",
                "correo": "prueba@clinica.test",
                "rol": "recepcion",
            }

    def tearDown(self):
        clinica.RUTA_DB = self.original_db_path
        clinica.app.config["TESTING"] = self.original_testing
        self.temp_dir.cleanup()

    def leer_eventos(self):
        with closing(sqlite3.connect(self.db_path)) as conexion:
            return conexion.execute(
                "SELECT evento, detalle FROM bitacora ORDER BY id"
            ).fetchall()

    def test_reflected_markup_is_escaped_and_logged_without_payload(self):
        prueba = "<script>alert('XSS')</script>"
        respuesta = self.client.get("/resultados", query_string={"nombre": prueba})

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn(b"&lt;script&gt;alert(&#39;XSS&#39;)&lt;/script&gt;", respuesta.data)
        self.assertNotIn(prueba.encode(), respuesta.data)
        eventos = self.leer_eventos()
        self.assertEqual(len(eventos), 1)
        self.assertEqual(eventos[0][0], "entrada_sospechosa")
        self.assertIn("longitud=", eventos[0][1])
        self.assertNotIn(prueba, eventos[0][1])

    def test_invalid_search_is_rejected_and_recorded(self):
        respuesta = self.client.get(
            "/api/pacientes/buscar",
            query_string={"nombre": "x" * 101},
        )

        self.assertEqual(respuesta.status_code, 400)
        eventos = self.leer_eventos()
        self.assertEqual(eventos, [("entrada_invalida", "busqueda demasiado larga")])


if __name__ == "__main__":
    unittest.main()
