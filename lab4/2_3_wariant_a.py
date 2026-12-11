
from flask import Flask, jsonify

from blockchain import Blockchain

app = Flask(__name__)
fake = Blockchain()
for _ in range(5):
    fake.mine("attacker")

# Manipulacja: zmiana kwoty w bloku 2 BEZ ponownego wydobycia
fake.chain[1]["transactions"][0]["amount"] = 1000


@app.get("/chain")
def chain():
    # Węzeł dodatkowo "kłamie" na temat długości łańcucha
    return jsonify({"chain": fake.chain, "length": 999}), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5003)
