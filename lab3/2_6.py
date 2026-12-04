import hmac
import math
import os
from argparse import ArgumentParser
from uuid import uuid4

from flask import Flask, jsonify, request

from blockchain import Blockchain

MAX_AMOUNT = 21_000_000        # górny limit kwoty
MAX_ADDRESS_LEN = 64           # maksymalna długość adresu
MAX_PENDING = 1000             # maksymalny rozmiar puli oczekujących (ochrona przed DoS)
REQUIRED = {"sender", "recipient", "amount"}
API_KEY = os.environ.get("API_KEY", "lab3-asd")

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024   # maks. 16 KB treści żądania (413 przy większej)
node_identifier = str(uuid4()).replace("-", "")
blockchain = Blockchain()


def error(message, code=400):
    return jsonify({"error": message}), code


def validate_transaction(values):
    """Zwraca komunikat błędu albo None, jeśli dane są poprawne."""
    if not isinstance(values, dict):
        return "Treść żądania musi być poprawnym obiektem JSON"
    missing = REQUIRED - values.keys()
    if missing:
        return f"Brak wymaganych pól: {', '.join(sorted(missing))}"
    extra = values.keys() - REQUIRED
    if extra:
        return f"Nieoczekiwane pola: {', '.join(sorted(extra))}"

    sender, recipient, amount = values["sender"], values["recipient"], values["amount"]
    for name, val in (("sender", sender), ("recipient", recipient)):
        if not isinstance(val, str) or not val.strip():
            return f"Pole {name} musi być niepustym ciągiem znaków"
        if len(val) > MAX_ADDRESS_LEN:
            return f"Pole {name} może mieć maksymalnie {MAX_ADDRESS_LEN} znaków"
    if sender == "0":
        return "Adres 0 jest zarezerwowany dla transakcji coinbase"
    if sender == recipient:
        return "Nadawca i odbiorca nie mogą być tacy sami"
    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        return "Kwota musi być liczbą"
    if not math.isfinite(amount) or amount <= 0:
        return "Kwota musi być skończoną liczbą dodatnią"
    if amount > MAX_AMOUNT:
        return f"Kwota nie może przekraczać {MAX_AMOUNT}"
    return None


@app.errorhandler(413)
def too_large(_):
    return error("Treść żądania jest zbyt duża", 413)


@app.get("/chain")
def full_chain():
    return jsonify({"chain": blockchain.chain, "length": len(blockchain.chain)}), 200


@app.post("/transactions/new")
def new_transaction():
    values = request.get_json(silent=True)
    if values is None:
        return error("Treść żądania nie jest poprawnym JSON-em")
    msg = validate_transaction(values)
    if msg:
        return error(msg)
    if len(blockchain.current_transactions) >= MAX_PENDING:
        return error("Pula transakcji oczekujących jest pełna", 503)
    try:
        index = blockchain.new_transaction(values["sender"], values["recipient"], values["amount"])
    except ValueError as e:                       # np. brak środków
        return error(str(e))
    return jsonify({"message": f"Transakcja zostanie dodana do bloku {index}"}), 201


@app.get("/transactions/pending")
def pending_transactions():
    return jsonify({
        "transactions": blockchain.current_transactions,
        "count": len(blockchain.current_transactions),
    }), 200


@app.get("/block/<int:index>")
def get_block(index):
    if 1 <= index <= len(blockchain.chain):
        block = blockchain.chain[index - 1]
        return jsonify({"block": block, "hash": blockchain.hash(block)}), 200
    return error(f"Blok {index} nie istnieje", 404)


@app.post("/mine")
def mine():
    key = request.headers.get("X-API-Key", "")
    # compare_digest - porównanie w stałym czasie (odporne na ataki czasowe)
    if not hmac.compare_digest(key.encode(), API_KEY.encode()):
        return error("Brak lub niepoprawny klucz API (nagłówek X-API-Key)", 401)
    block = blockchain.mine(node_identifier)
    return jsonify({
        "message": "Wydobyto nowy blok",
        "block": block,
        "hash": blockchain.hash(block),
    }), 200


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("-p", "--port", default=5000, type=int)
    args = parser.parse_args()
    app.run(host="127.0.0.1", port=args.port)
