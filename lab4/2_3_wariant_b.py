from time import time

from flask import Flask, jsonify

from blockchain import Blockchain

app = Flask(__name__)
fake = Blockchain(difficulty=2)          # łatwiejsza trudność - szybsze wydobycie
start = time()
for _ in range(5):
    fake.mine("attacker")

# Manipulacja w bloku 2 i ponowne wydobycie bloków 2-6 z trudnością 2
fake.chain[1]["transactions"][0]["amount"] = 1000
for i in range(1, len(fake.chain)):
    fake.chain[i]["previous_hash"] = fake.hash(fake.chain[i - 1])
    fake.proof_of_work(fake.chain[i])
print(f"Sfałszowany łańcuch ({len(fake.chain)} bloków, trudność 2) gotowy w {time() - start:.3f} s")
print("Poprawny według reguł atakującego (trudność 2):", fake.valid_chain(fake.chain))


@app.get("/chain")
def chain():
    return jsonify({"chain": fake.chain, "length": 999}), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5003)
