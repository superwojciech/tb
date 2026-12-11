import hashlib
import json
from time import time
from urllib.parse import urlparse

import requests


class Blockchain:
    def __init__(self, difficulty=4):
        self.chain = []
        self.current_transactions = []   # pula transakcji oczekujących
        self.difficulty = difficulty     # liczba wiodących zer skrótu
        self.nodes = set()               # znane węzły sieci (host:port)
        self.create_genesis_block()

    def create_genesis_block(self):
        self.chain.append({
            "index": 1,
            "timestamp": 0,
            "transactions": [],
            "nonce": 0,
            "previous_hash": "0",
        })

    @staticmethod
    def hash(block):
        return hashlib.sha256(json.dumps(block, sort_keys=True).encode()).hexdigest()

    @property
    def last_block(self):
        return self.chain[-1]

    def get_balance(self, address):
        balance = 0
        transactions = [tx for block in self.chain for tx in block["transactions"]]
        transactions += self.current_transactions
        for tx in transactions:
            if tx["recipient"] == address:
                balance += tx["amount"]
            if tx["sender"] == address:
                balance -= tx["amount"]
        return balance

    def new_transaction(self, sender, recipient, amount):
        if sender != "0" and self.get_balance(sender) < amount:
            raise ValueError(f"Brak środków: saldo {sender} = {self.get_balance(sender)}")
        self.current_transactions.append({
            "sender": sender,
            "recipient": recipient,
            "amount": amount,
        })
        return self.last_block["index"] + 1

    def proof_of_work(self, block):
        block["nonce"] = 0
        computed_hash = self.hash(block)
        while not computed_hash.startswith("0" * self.difficulty):
            block["nonce"] += 1
            computed_hash = self.hash(block)
        return computed_hash

    def mine(self, miner_address):
        reward = {"sender": "0", "recipient": miner_address, "amount": 1}
        block = {
            "index": len(self.chain) + 1,
            "timestamp": time(),
            "transactions": [reward] + self.current_transactions,
            "nonce": 0,
            "previous_hash": self.hash(self.last_block),
        }
        self.proof_of_work(block)
        self.current_transactions = []
        self.chain.append(block)
        return block

    def valid_chain(self, chain):
        if chain[0] != self.chain[0]:
            return False
        for i in range(1, len(chain)):
            previous, block = chain[i - 1], chain[i]
            if block["previous_hash"] != self.hash(previous):
                return False
            if not self.hash(block).startswith("0" * self.difficulty):
                return False
        return True

    # --- lab. 4, Przykład 1: rejestracja węzłów i konsensus ---
    def register_node(self, address):
        parsed = urlparse(address)
        if parsed.netloc:
            self.nodes.add(parsed.netloc)
        elif parsed.path:
            self.nodes.add(parsed.path)
        else:
            raise ValueError("Niepoprawny adres węzła")

    def resolve_conflicts(self):
        new_chain = None
        max_length = len(self.chain)
        for node in self.nodes:
            try:
                response = requests.get(f"http://{node}/chain", timeout=5)
            except requests.RequestException:
                continue  # węzeł niedostępny
            if response.status_code != 200:
                continue
            try:
                chain = response.json()["chain"]
                # Nie ufamy polu "length" - liczymy długość samodzielnie
                valid = len(chain) > max_length and self.valid_chain(chain)
            except (ValueError, KeyError, TypeError):
                continue  # odpowiedź w niepoprawnym formacie
            if valid:
                max_length, new_chain = len(chain), chain
        if new_chain:
            self.chain = new_chain
            return True
        return False
