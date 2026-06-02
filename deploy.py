from web3 import Web3
from solcx import compile_standard, install_solc
import json

# 1. Connect to Ganache
ganache_url = "http://127.0.0.1:7545"
w3 = Web3(Web3.HTTPProvider(ganache_url))

if not w3.is_connected():
    raise Exception("❌ Failed to connect to Ganache")

# 2. Default account
w3.eth.default_account = w3.eth.accounts[0]

# 3. Load Solidity file
with open("Bank.sol", "r") as file:
    source_code = file.read()

# 4. Compile contract
install_solc("0.8.0")

compiled_sol = compile_standard(
    {
        "language": "Solidity",
        "sources": {
            "Bank.sol": {"content": source_code}
        },
        "settings": {
            "outputSelection": {
                "*": {
                    "*": ["abi", "evm.bytecode"]
                }
            }
        },
    },
    solc_version="0.8.0",
)

# 5. Extract ABI + Bytecode
abi = compiled_sol["contracts"]["Bank.sol"]["Bank"]["abi"]
bytecode = compiled_sol["contracts"]["Bank.sol"]["Bank"]["evm"]["bytecode"]["object"]

# 6. Deploy contract
Bank = w3.eth.contract(abi=abi, bytecode=bytecode)

tx_hash = Bank.constructor().transact()
tx_receipt = w3.eth.wait_for_transaction_receipt(tx_hash)

contract_address = tx_receipt.contractAddress

print("✅ Contract deployed at:", contract_address)

# 7. Save ABI
with open("abi.json", "w") as f:
    json.dump(abi, f)

# 8. Save contract address (ONLY ONCE)
with open("contract_address.txt", "w") as f:
    f.write(contract_address)