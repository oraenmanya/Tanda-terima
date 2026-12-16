import argparse
from contextlib import contextmanager
import json
import os
import sqlite3
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit


APP_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = Path(
    os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share")
) / "ArsipHijau"


def connect_database(database_path):
    connection = sqlite3.connect(database_path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS receipt_history (
            sequence INTEGER PRIMARY KEY AUTOINCREMENT,
            record_id TEXT NOT NULL UNIQUE,
            receipt_id TEXT NOT NULL,
            tanggal TEXT NOT NULL DEFAULT '',
            kode TEXT NOT NULL DEFAULT '',
            nama TEXT NOT NULL DEFAULT '',
            company TEXT NOT NULL DEFAULT '',
            supplier TEXT NOT NULL DEFAULT '',
            no_invoice TEXT NOT NULL DEFAULT '',
            no_faktur TEXT NOT NULL DEFAULT '',
            no_po TEXT NOT NULL DEFAULT '',
            no_gr TEXT NOT NULL DEFAULT '',
            keterangan TEXT NOT NULL DEFAULT '',
            nominal REAL
        )
        """
    )
    columns = {
        row["name"] for row in connection.execute("PRAGMA table_info(receipt_history)")
    }
    for column in ("no_po", "no_gr"):
        if column not in columns:
            connection.execute(
                "ALTER TABLE receipt_history ADD COLUMN %s TEXT NOT NULL DEFAULT ''"
                % column
            )
    return connection


@contextmanager
def database(database_path):
    connection = connect_database(database_path)
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def record_from_row(row):
    return {
        "recordId": row["record_id"],
        "id": row["receipt_id"],
        "tanggal": row["tanggal"],
        "kode": row["kode"],
        "nama": row["nama"],
        "company": row["company"],
        "supplier": row["supplier"],
        "noInvoice": row["no_invoice"],
        "noFaktur": row["no_faktur"],
        "noPO": row["no_po"],
        "noGR": row["no_gr"],
        "keterangan": row["keterangan"],
        "nominal": row["nominal"],
    }


def normalize_record(record):
    if not isinstance(record, dict):
        raise ValueError("Setiap data riwayat harus berupa objek.")
    return (
        str(record.get("recordId") or uuid.uuid4()),
        str(record.get("id") or ""),
        str(record.get("tanggal") or ""),
        str(record.get("kode") or ""),
        str(record.get("nama") or ""),
        str(record.get("company") or ""),
        str(record.get("supplier") or ""),
        str(record.get("noInvoice") or ""),
        str(record.get("noFaktur") or ""),
        str(record.get("noPO") or ""),
        str(record.get("noGR") or ""),
        str(record.get("keterangan") or ""),
        float(record["nominal"]) if record.get("nominal") not in (None, "") else None,
    )


def create_handler(database_path):
    class RequestHandler(BaseHTTPRequestHandler):
        def send_json(self, status, value):
            payload = json.dumps(value, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(payload)

        def read_json(self):
            length = int(self.headers.get("Content-Length", "0"))
            if length > 2 * 1024 * 1024:
                raise ValueError("Ukuran data terlalu besar.")
            return json.loads(self.rfile.read(length).decode("utf-8"))

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/api/history":
                with database(database_path) as connection:
                    rows = connection.execute(
                        "SELECT * FROM receipt_history ORDER BY sequence DESC"
                    ).fetchall()
                self.send_json(200, [record_from_row(row) for row in rows])
                return
            if path in ("/", "/index.html"):
                try:
                    content = (APP_DIR / "index.html").read_bytes()
                except OSError:
                    self.send_json(500, {"error": "File index.html tidak dapat dibaca."})
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(content)
                return
            self.send_json(404, {"error": "Halaman tidak ditemukan."})

        def do_POST(self):
            if urlsplit(self.path).path != "/api/history":
                self.send_json(404, {"error": "Endpoint tidak ditemukan."})
                return
            try:
                records = self.read_json()
                if not isinstance(records, list) or not records:
                    raise ValueError("Data riwayat harus berupa daftar yang tidak kosong.")
                normalized = [normalize_record(record) for record in records]
                with database(database_path) as connection:
                    connection.executemany(
                        """
                        INSERT INTO receipt_history (
                            record_id, receipt_id, tanggal, kode, nama, company,
                            supplier, no_invoice, no_faktur, no_po, no_gr,
                            keterangan, nominal
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        normalized,
                    )
                self.send_json(
                    201,
                    [
                        {
                            "recordId": row[0],
                            "id": row[1],
                            "tanggal": row[2],
                            "kode": row[3],
                            "nama": row[4],
                            "company": row[5],
                            "supplier": row[6],
                            "noInvoice": row[7],
                            "noFaktur": row[8],
                            "noPO": row[9],
                            "noGR": row[10],
                            "keterangan": row[11],
                            "nominal": row[12],
                        }
                        for row in normalized
                    ],
                )
            except (ValueError, json.JSONDecodeError, UnicodeDecodeError) as error:
                self.send_json(400, {"error": str(error)})
            except sqlite3.IntegrityError:
                self.send_json(409, {"error": "ID rincian riwayat sudah digunakan."})
            except sqlite3.Error:
                self.send_json(500, {"error": "Database SQLite gagal menyimpan riwayat."})

        def do_PUT(self):
            prefix = "/api/history/"
            path = urlsplit(self.path).path
            if not path.startswith(prefix):
                self.send_json(404, {"error": "Riwayat tidak ditemukan."})
                return
            record_id = unquote(path[len(prefix):])
            if not record_id or "/" in record_id:
                self.send_json(404, {"error": "Riwayat tidak ditemukan."})
                return
            try:
                record = self.read_json()
                if not isinstance(record, dict):
                    raise ValueError("Data riwayat harus berupa objek.")
                normalized = normalize_record({**record, "recordId": record_id})
                with database(database_path) as connection:
                    result = connection.execute(
                        """
                        UPDATE receipt_history SET
                            receipt_id=?, tanggal=?, kode=?, nama=?, company=?,
                            supplier=?, no_invoice=?, no_faktur=?, no_po=?, no_gr=?,
                            keterangan=?, nominal=?
                        WHERE record_id=?
                        """,
                        (*normalized[1:], record_id),
                    )
                if result.rowcount == 0:
                    self.send_json(404, {"error": "Riwayat tidak ditemukan."})
                    return
                self.send_json(200, {"ok": True})
            except (ValueError, json.JSONDecodeError, UnicodeDecodeError) as error:
                self.send_json(400, {"error": str(error)})
            except sqlite3.Error:
                self.send_json(500, {"error": "Database SQLite gagal memperbarui riwayat."})

        def do_DELETE(self):
            prefix = "/api/history/"
            path = urlsplit(self.path).path
            if not path.startswith(prefix) or not path[len(prefix):]:
                self.send_json(404, {"error": "Riwayat tidak ditemukan."})
                return
            record_id = unquote(path[len(prefix):])
            try:
                with database(database_path) as connection:
                    result = connection.execute(
                        "DELETE FROM receipt_history WHERE record_id=?",
                        (record_id,),
                    )
                if result.rowcount == 0:
                    self.send_json(404, {"error": "Riwayat tidak ditemukan."})
                    return
                self.send_json(200, {"ok": True})
            except sqlite3.Error:
                self.send_json(500, {"error": "Database SQLite gagal menghapus riwayat."})

        def log_message(self, format_string, *args):
            print("%s - %s" % (self.address_string(), format_string % args))

    return RequestHandler


def main():
    parser = argparse.ArgumentParser(description="Server Arsip Hijau dengan database SQLite.")
    parser.add_argument("--host", default="127.0.0.1", help="Alamat bind (default: localhost).")
    parser.add_argument("--port", type=int, default=4173, help="Port HTTP (default: 4173).")
    parser.add_argument(
        "--database",
        type=Path,
        default=DEFAULT_DATA_DIR / "riwayat.sqlite3",
        help="Lokasi file SQLite.",
    )
    args = parser.parse_args()
    args.database.parent.mkdir(parents=True, exist_ok=True)
    with database(args.database):
        pass
    server = ThreadingHTTPServer((args.host, args.port), create_handler(args.database))
    print("Arsip Hijau berjalan di http://%s:%s" % (args.host, args.port))
    print("Database riwayat: %s" % args.database)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer dihentikan.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
