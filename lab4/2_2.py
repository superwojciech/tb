import math
from argparse import ArgumentParser
from uuid import uuid4

from flask import Flask, jsonify, request

from blockchain_2_2 import Blockchain

MAX_AMOUNT = 21_000_000        # górny limit kwoty
MAX_ADDRESS_LEN = 64           # maksymalna długość adresu
MAX_PENDING = 1000             # maksymalny rozmiar puli oczekujących (ochrona przed DoS)
REQUIRED = {"sender", "recipient", "amount"}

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


# --- lab. 4, Przykład 2: sieć węzłów ---
@app.post("/nodes/register")
def register_nodes():
    values = request.get_json(silent=True) or {}
    nodes = values.get("nodes")
    if not nodes or not isinstance(nodes, list):
        return error("Podaj liste wezlow w polu 'nodes'")
    try:
        for node in nodes:
            blockchain.register_node(node)
    except (ValueError, TypeError, AttributeError):
        return error(f"Niepoprawny adres wezla: {node!r}")
    return jsonify({"message": "Dodano wezly", "total_nodes": sorted(blockchain.nodes)}), 201


@app.post("/nodes/resolve")
def consensus():
    replaced = blockchain.resolve_conflicts()
    message = "Lancuch zostal zastapiony" if replaced else "Lancuch lokalny jest aktualny"
    response = {"message": message, "chain": blockchain.chain}
    if replaced:
        response["restored_transactions"] = blockchain.restored    # wróciły do puli
        response["rejected_transactions"] = blockchain.rejected    # brak środków
    return jsonify(response), 200


@app.post("/mine")
def mine():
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
