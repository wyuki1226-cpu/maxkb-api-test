import threading
import pytest
from werkzeug.serving import make_server
from core.engine import APIClient
from mock_server.app import create_app


@pytest.fixture(scope="session")
def ticket_server():
    app = create_app()
    server = make_server("127.0.0.1", 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}", app
    server.shutdown()
    thread.join(timeout=3)
    server.server_close()


@pytest.fixture
def client(ticket_server):
    api = APIClient(ticket_server[0])
    yield api
    api.close()
