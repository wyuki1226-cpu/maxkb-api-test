import json
import subprocess


DB_QUERY_SCRIPT = r"""
import sys
import json
import psycopg
from psycopg.rows import dict_row

sys.path.insert(0, "/opt/maxkb-app/apps")
from maxkb.conf import ConfigManager

cfg = ConfigManager.load_user_config().get_db_setting()
document_id = sys.argv[1]

with psycopg.connect(
    host=cfg["HOST"],
    port=cfg["PORT"],
    dbname=cfg["NAME"],
    user=cfg["USER"],
    password=cfg["PASSWORD"],
    connect_timeout=5,
    autocommit=True,
    row_factory=dict_row,
    options=(
        "-c default_transaction_read_only=on "
        "-c statement_timeout=5000"
    ),
) as conn:
    document = conn.execute(
        "SELECT id, knowledge_id, name, status, is_active "
        "FROM document WHERE id = %s",
        (document_id,),
    ).fetchone()

    paragraphs = conn.execute(
        "SELECT id, document_id, knowledge_id, content "
        "FROM paragraph WHERE document_id = %s "
        "ORDER BY position, id",
        (document_id,),
    ).fetchall()

print(json.dumps(
    {"document": document, "paragraphs": paragraphs},
    default=str,
    ensure_ascii=False,
))
"""


def read_document_from_db(document_id):
    result = subprocess.run(
        [
            "docker", "exec", "maxkb-study", "python",
            "-c", DB_QUERY_SCRIPT, str(document_id),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=20,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"数据库查询失败：{result.stderr}"
        )

    return json.loads(result.stdout)