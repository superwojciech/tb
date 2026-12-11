from argparse import ArgumentParser
from time import time

from flask import Flask, jsonify

from blockchain import Blockchain

parser = ArgumentParser()
parser.add_argument("--blocks", type=int, default=10, help="liczba bloków łańcucha (z genezą)")
args = parser.parse_args()

app = Flask(__name__)
fake = Blockchain(difficulty=4)          # ta sama trudność co w uczciwej sieci
start = time()
while len(fake.chain) < args.blocks:
    fake.mine("attacker")

# Manipulacja w bloku 2 i ponowne wydobycie bloku 2 oraz wszystkich kolejnych
fake.chain[1]["transactions"][0]["amount"] = 1000
for i in range(1, len(fake.chain)):
    fake.chain[i]["previous_hash"] = fake.hash(fake.chain[i - 1])
    fake.proof_of_work(fake.chain[i])
print(f"Sfałszowany łańcuch ({len(fake.chain)} bloków, trudność 4) gotowy w {time() - start:.2f} s")
print("Poprawny według reguł sieci:", fake.valid_chain(fake.chain))


@app.get("/chain")
def chain():
    return jsonify({"chain": fake.chain, "length": len(fake.chain)}), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5003)
