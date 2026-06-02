from web3 import Web3
from solcx import compile_standard, install_solc
import json

# 1. Connect to Ganache
ganache_url = "http://127.0.0.1:7545"
w3 = Web3(Web3.HTTPProvider(ganache_url))
assert w3.is_connected(), "Failed to connect to Ganache"

# 2. Set default account (use first Ganache account)
w3.eth.default_account = w3.eth.accounts[0]

# 3. Load Solidity source code
with open("Bank.sol", "r") as file:
    source_code = file.read()

# 4. Compile the contract
install_solc("0.8.0")  # Install if not already
compiled_sol = compile_standard(
    {
        "language": "Solidity",
        "sources": {"Bank.sol": {"content": source_code}},
        "settings": {
            "outputSelection": {
                "*": {
                    "*": ["abi", "metadata", "evm.bytecode", "evm.sourceMap"]
                }
            }
        },
    },
    solc_version="0.8.0",
)

# 5. Save ABI and Bytecode
abi = compiled_sol["contracts"]["Bank.sol"]["Bank"]["abi"]
bytecode = compiled_sol["contracts"]["Bank.sol"]["Bank"]["evm"]["bytecode"]["object"]

# 6. Deploy the contract
Bank = w3.eth.contract(abi=abi, bytecode=bytecode)
tx_hash = Bank.constructor().transact()
tx_receipt = w3.eth.wait_for_transaction_receipt(tx_hash)

print("✅ Contract deployed at:", tx_receipt.contractAddress)

# 7. Save ABI and contract address to file
with open("abi.json", "w") as f:
    json.dump(abi, f)

with open("contract_address.txt", "w") as f:
    f.write(tx_receipt.contractAddress)
