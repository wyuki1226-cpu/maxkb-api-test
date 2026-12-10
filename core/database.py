"""Read-only PostgreSQL inspection with parameterized queries."""
import psycopg


class Database:
    def __init__(self, dsn):
        self.connection = psycopg.connect(dsn, autocommit=True)
        self.connection.read_only = True

    def query(self, sql, params=()):
        with self.connection.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall()

    def document(self, document_id):
        return self.query("SELECT id, status FROM document WHERE id = %s", (document_id,))

    def paragraphs(self, document_id):
        return self.query("SELECT id, content FROM paragraph WHERE document_id = %s", (document_id,))

    def close(self):
        self.connection.close()
