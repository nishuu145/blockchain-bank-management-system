import os
import json
from flask import Flask, render_template, request
from web3 import Web3
from eth_utils import keccak

def get_event_signature_hash(event_signature: str):
    return keccak(text=event_signature).hex()

# --- Configuration ---
DEPOSITED_SIG = get_event_signature_hash("Deposited(address,uint256)")
WITHDRAWN_SIG = get_event_signature_hash("Withdrawn(address,uint256)")

# Connect to Ganache
ganache_url = "http://127.0.0.1:7545"
w3 = Web3(Web3.HTTPProvider(ganache_url))

# Basic connection check
if not w3.is_connected():
    print("❌ ERROR: Could not connect to Ganache. Ensure Ganache is running on port 7545.")
    exit()

# --- Path & Flask Setup ---
# This forces Flask to look at the exact folder where this app.py file lives
base_dir = os.path.dirname(os.path.abspath(__file__))
template_dir = os.path.join(base_dir, 'templates')

# DEBUG LOGS: These will print in your terminal so we can see the truth!
print("-" * 30)
print(f"DEBUG: Looking for templates in: {template_dir}")
if os.path.exists(template_dir):
    print(f"DEBUG: Files found inside templates folder: {os.listdir(template_dir)}")
else:
    print("DEBUG: ❌ FOLDER NOT FOUND: The 'templates' folder is missing from this path!")
print("-" * 30)

app = Flask(__name__, template_folder=template_dir)

# Load ABI and contract address using absolute paths
try:
    with open(os.path.join(base_dir, "abi.json")) as f:
        abi = json.load(f)

    with open(os.path.join(base_dir, "contract_address.txt")) as f:
        contract_address = f.read().strip()
    
    contract = w3.eth.contract(address=contract_address, abi=abi)
except FileNotFoundError:
    print("❌ ERROR: abi.json or contract_address.txt not found. Run deploy.py first!")
    exit()

default_account = w3.eth.accounts[0]  # Using the first Ganache account

@app.route("/", methods=["GET", "POST"])
def index():
    message = ""
    # Fetch current balance
    balance_wei = contract.functions.getBalance().call({'from': default_account})
    balance = w3.from_wei(balance_wei, 'ether')

    # Handle deposit or withdrawal
    if request.method == "POST":
        action = request.form["action"]
        amount_eth = float(request.form["amount"])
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
                message = f"✅ Withdrew {amount_eth} ETH"
            
            # Update balance after transaction
            balance_wei = contract.functions.getBalance().call({'from': default_account})
            balance = w3.from_wei(balance_wei, 'ether')
            
        except Exception as e:
            message = f"❌ Error: {str(e)}"

    # Fetch and decode logs for transaction history
    tx_log = []
    try:
        raw_logs = w3.eth.get_logs({
            "fromBlock": 0,
            "toBlock": "latest",
            "address": contract_address
        })

        for log in raw_logs:
            try:
                topic0 = log['topics'][0].hex()
                if topic0 == DEPOSITED_SIG:
                    event = contract.events.Deposited().process_log(log)
                    tx_type = "Deposit"
                elif topic0 == WITHDRAWN_SIG:
                    event = contract.events.Withdrawn().process_log(log)
                    tx_type = "Withdraw"
                else:
                    continue 

                user = event['args']['user']
                amount = w3.from_wei(event['args']['amount'], 'ether')
                tx_hash_short = event['transactionHash'].hex()[:10] + "..."

                if user == default_account:
                    tx_log.append({
                        "type": tx_type,
                        "amount": amount,
                        "tx_hash": tx_hash_short
                    })

            except Exception as e:
                print("Error decoding log:", e)

        tx_log = tx_log[::-1] # Show newest transactions first

    except Exception as e:
        print("⚠️ Error fetching transaction history:", e)

    return render_template("index.html", balance=balance, message=message, tx_log=tx_log)

if __name__ == "__main__":
    app.run(debug=True)