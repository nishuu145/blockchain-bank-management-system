import os
import json
from flask import Flask, render_template, request
from web3 import Web3
from eth_utils import keccak

# -------------------------------
# Event signature hashing
# -------------------------------
def get_event_signature_hash(event_signature: str):
    return keccak(text=event_signature).hex()

DEPOSITED_SIG = get_event_signature_hash("Deposited(address,uint256)")
WITHDRAWN_SIG = get_event_signature_hash("Withdrawn(address,uint256)")

# -------------------------------
# Connect to Ganache
# -------------------------------
ganache_url = "http://127.0.0.1:7545"
w3 = Web3(Web3.HTTPProvider(ganache_url))

if not w3.is_connected():
    print("❌ ERROR: Cannot connect to Ganache. Start Ganache on port 7545.")
    exit()

# -------------------------------
# Setup paths
# -------------------------------
base_dir = os.path.dirname(os.path.abspath(__file__))
template_dir = os.path.join(base_dir, "templates")

print("-" * 40)
print(f"DEBUG: Template path: {template_dir}")
if os.path.exists(template_dir):
    print("DEBUG files:", os.listdir(template_dir))
else:
    print("❌ Templates folder not found!")
print("-" * 40)

# Flask app
app = Flask(__name__, template_folder=template_dir)

# -------------------------------
# Load ABI + Contract safely
# -------------------------------
try:
    abi_path = os.path.join(base_dir, "abi.json")
    address_path = os.path.join(base_dir, "contract_address.txt")

    with open(abi_path) as f:
        abi = json.load(f)

    with open(address_path) as f:
        contract_address = f.read().strip()

    if not contract_address:
        print("❌ Contract address is empty. Run deploy.py again.")
        exit()

    contract_address = Web3.to_checksum_address(contract_address)

    contract = w3.eth.contract(address=contract_address, abi=abi)

except FileNotFoundError:
    print("❌ ABI or contract_address.txt missing. Run deploy.py first.")
    exit()

# -------------------------------
# Default account
# -------------------------------
if len(w3.eth.accounts) == 0:
    print("❌ No Ganache accounts found.")
    exit()

default_account = w3.eth.accounts[0]

# -------------------------------
# ROUTE
# -------------------------------
@app.route("/", methods=["GET", "POST"])
def index():
    message = ""

    try:
        # Get balance
        balance_wei = contract.functions.getBalance().call({
            "from": default_account
        })
        balance = w3.from_wei(balance_wei, "ether")

    except Exception as e:
        return f"❌ Contract call failed: {str(e)}"

    # ---------------------------
    # Handle transactions
    # ---------------------------
    if request.method == "POST":
        action = request.form.get("action")
        amount_eth = float(request.form.get("amount"))
        amount_wei = w3.to_wei(amount_eth, "ether")

        try:
            if action == "deposit":
                tx_hash = contract.functions.deposit().transact({
                    "from": default_account,
                    "value": amount_wei
                })
                w3.eth.wait_for_transaction_receipt(tx_hash)
                message = f"✅ Deposited {amount_eth} ETH"

            elif action == "withdraw":
                tx_hash = contract.functions.withdraw(amount_wei).transact({
                    "from": default_account
                })
                w3.eth.wait_for_transaction_receipt(tx_hash)
                message = f"✅ Withdrawn {amount_eth} ETH"

        except Exception as e:
            message = f"❌ Transaction Error: {str(e)}"

        # refresh balance
        try:
            balance_wei = contract.functions.getBalance().call({
                "from": default_account
            })
            balance = w3.from_wei(balance_wei, "ether")
        except Exception as e:
            message = f"❌ Balance update failed: {str(e)}"

    # -------------------------------
    # Transaction history logs
    # -------------------------------
    tx_log = []

    try:
        logs = w3.eth.get_logs({
            "fromBlock": 0,
            "toBlock": "latest",
            "address": contract_address
        })

        for log in logs:
            try:
                topic0 = log["topics"][0].hex()

                if topic0 == DEPOSITED_SIG:
                    event = contract.events.Deposited().process_log(log)
                    tx_type = "Deposit"
                elif topic0 == WITHDRAWN_SIG:
                    event = contract.events.Withdrawn().process_log(log)
                    tx_type = "Withdraw"
                else:
                    continue

                user = event["args"]["user"]
                amount = w3.from_wei(event["args"]["amount"], "ether")
                tx_hash_short = event["transactionHash"].hex()[:10] + "..."

                if user.lower() == default_account.lower():
                    tx_log.append({
                        "type": tx_type,
                        "amount": amount,
                        "tx_hash": tx_hash_short
                    })

            except Exception as e:
                print("Log decode error:", e)

        tx_log.reverse()

    except Exception as e:
        print("⚠️ Log fetch error:", e)

    # -------------------------------
    # Render page
    # -------------------------------
    return render_template(
        "index.html",
        balance=balance,
        message=message,
        tx_log=tx_log
    )

# -------------------------------
# RUN APP
# -------------------------------
if __name__ == "__main__":
    app.run(debug=True)