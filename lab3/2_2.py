from argparse import ArgumentParser

import requests

from blockchain import Blockchain

parser = ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:5000")
parser.add_argument("--api-key", default="lab3_key_asd")
args = parser.parse_args()
URL, HEADERS = args.url, {"X-API-Key": args.api_key}


def mine():
    r = requests.post(f"{URL}/mine", headers=HEADERS)
    r.raise_for_status()
    return r.json()

first = mine()
node_id = first["block"]["transactions"][0]["recipient"]
for _ in range(4):
    mine()
print("Identyfikator węzła:", node_id)

expected = {}                                     # indeks bloku -> oczekiwane transakcje
for round_no in (1, 2):
    print(f"\n=== Scenariusz {round_no} ===")
    sent = []
    for recipient, amount in (("Bob", 1), ("Carol", 0.5), ("Dave", 0.25)):
        tx = {"sender": node_id, "recipient": recipient, "amount": amount}
        r = requests.post(f"{URL}/transactions/new", json=tx)
        print(f"POST /transactions/new {recipient:<5} {amount:<4} -> {r.status_code} {r.json()}")
        sent.append(tx)
        target_block = int(r.json()["message"].split()[-1])
    m = mine()
    print(f"POST /mine -> blok {m['block']['index']}, hash {m['hash'][:16]}...")
    expected[target_block] = sent
    chain = requests.get(f"{URL}/chain").json()
    print(f"GET /chain -> length = {chain['length']}")

print("\n=== Weryfikacja odpowiedzi /chain ===")
blocks = chain["chain"]
for index, txs in expected.items():
    block = blocks[index - 1]
    ok = block["transactions"][1:] == txs
    print(f"Blok {index}: transakcje zgodne z wysłanymi: {ok}")

bc = Blockchain()
links_ok = all(blocks[i]["previous_hash"] == bc.hash(blocks[i - 1]) for i in range(1, len(blocks)))
print("Wszystkie previous_hash zgodne ze skrótem poprzedniego bloku:", links_ok)
print("valid_chain():", bc.valid_chain(blocks))
