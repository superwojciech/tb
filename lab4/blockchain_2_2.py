
import json

import requests

from blockchain import Blockchain as BaseBlockchain


def _key(tx):
    return json.dumps(tx, sort_keys=True)


class Blockchain(BaseBlockchain):
    def resolve_conflicts(self):
        new_chain = None
        max_length = len(self.chain)
        for node in self.nodes:
            try:
                response = requests.get(f"http://{node}/chain", timeout=5)
            except requests.RequestException:
                continue
            if response.status_code != 200:
                continue
            try:
                chain = response.json()["chain"]
                valid = len(chain) > max_length and self.valid_chain(chain)
            except (ValueError, KeyError, TypeError):
                continue
            if valid:
                max_length, new_chain = len(chain), chain
        if not new_chain:
            return False
        self.replace_chain(new_chain)
        return True

    def fork_point(self, chain):
        """Indeks pierwszego bloku, którym łańcuchy się różnią."""
        fork = 0
        while fork < len(self.chain) and fork < len(chain) and self.chain[fork] == chain[fork]:
            fork += 1
        return fork

    def replace_chain(self, new_chain):
        """Zastępuje łańcuch i przywraca do puli transakcje z osieroconych bloków."""
        # 1. Punkt rozwidlenia - pierwszy blok, którym łańcuchy się różnią
        orphaned_blocks = self.chain[self.fork_point(new_chain):]

        # 2. Kandydaci do puli: transakcje z osieroconych bloków + dotychczasowa pula
        candidates = [tx for block in orphaned_blocks for tx in block["transactions"]
                      if tx["sender"] != "0"]
        candidates += self.current_transactions

        # 3. Zastąpienie łańcucha i odbudowa puli z kontrolą salda
        in_new_chain = {}
        for block in new_chain:
            for tx in block["transactions"]:
                in_new_chain[_key(tx)] = in_new_chain.get(_key(tx), 0) + 1

        self.chain = new_chain
        self.current_transactions = []
        self.restored, self.rejected = [], []
        for tx in candidates:
            k = _key(tx)
            if in_new_chain.get(k, 0) > 0:          # już zatwierdzona w nowym łańcuchu
                in_new_chain[k] -= 1
                continue
            if self.get_balance(tx["sender"]) < tx["amount"]:
                self.rejected.append(tx)            # brak środków w nowym łańcuchu
                continue
            self.current_transactions.append(tx)    # get_balance uwzględnia już pulę
            self.restored.append(tx)
