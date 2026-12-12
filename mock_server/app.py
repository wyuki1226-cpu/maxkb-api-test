"""Synthetic after-sales dependency. This is NOT a simulated MaxKB system."""
import time
from flask import Flask, jsonify, request
import os


def create_app():
    app = Flask(__name__)
    app.config["CALLS"] = []

    app.config["TICKET_TIMEOUT_SECONDS"] = float(
        os.environ.get("TICKET_TIMEOUT_SECONDS", "0.4")
    )

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/tickets/<ticket_id>")
    def ticket(ticket_id):
        app.config["CALLS"].append({"ticket_id": ticket_id})
        if ticket_id == "TK-TIMEOUT":
            time.sleep(app.config["TICKET_TIMEOUT_SECONDS"])
        if ticket_id == "TK-500":
            return jsonify(error="service unavailable"), 500
        if ticket_id not in ("TK-1001", "TK-TIMEOUT"):
            return jsonify(error="ticket not found"), 404
        return {"ticket_id": ticket_id, "product": "Aurora A1", "status": "repairing"}

    @app.get("/tickets")
    def missing():
        return jsonify(error="ticket_id required"), 400

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=9001)
