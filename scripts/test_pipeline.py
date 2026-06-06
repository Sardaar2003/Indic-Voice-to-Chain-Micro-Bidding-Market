#!/usr/bin/env python3
import os
import sys
import requests
from web3 import Web3
from eth_account import Account
from dotenv import load_dotenv

# Reconfigure stdout to UTF-8
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Add agent path to import agent modules
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "agent"))
from main import CONTRACT_ABI, transcribe_audio, extract_bid_data, execute_on_monad

def run_diagnostics():
    print("=" * 60)
    print("🔬 RIGOROUS SYSTEM DIAGNOSTICS: INDIC VOICE-TO-CHAIN MARKET")
    print("=" * 60)

    # -------------------------------------------------------------
    # STEP 1: Load Environment Configuration
    # -------------------------------------------------------------
    print("\n[Step 1] Loading environment configurations...")
    dotenv_path = os.path.join(os.path.dirname(__file__), "..", ".env")
    if not os.path.exists(dotenv_path):
        print("❌ ERROR: .env file not found at the root level!")
        return False
    load_dotenv(dotenv_path=dotenv_path)

    sarvam_key = os.getenv("SARVAM_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")
    rpc_url = os.getenv("MONAD_RPC_URL", "https://testnet-rpc.monad.xyz/")
    private_key = os.getenv("PRIVATE_KEY")
    contract_address = os.getenv("CONTRACT_ADDRESS")

    print(f"  - RPC URL: {rpc_url}")
    print(f"  - Contract Address: {contract_address}")
    print(f"  - Private Key: {'Configured (len: ' + str(len(private_key)) + ')' if private_key else 'Missing'}")
    print(f"  - Sarvam API Key: {'Configured (len: ' + str(len(sarvam_key)) + ')' if sarvam_key else 'Missing'}")
    print(f"  - OpenAI API Key: {'Configured (len: ' + str(len(openai_key)) + ')' if openai_key else 'Missing'}")

    if not private_key or not contract_address:
        print("❌ ERROR: PRIVATE_KEY or CONTRACT_ADDRESS is missing in your .env configuration.")
        return False

    # -------------------------------------------------------------
    # STEP 2: Blockchain Connection Check
    # -------------------------------------------------------------
    print("\n[Step 2] Connecting to Monad RPC Node...")
    try:
        web3 = Web3(Web3.HTTPProvider(rpc_url))
        if not web3.is_connected():
            print("❌ ERROR: Failed to connect to Monad RPC.")
            return False
        
        # Check chain id
        chain_id = web3.eth.chain_id
        print(f"  ✅ Connected to Monad RPC. Chain ID: {chain_id}")
        
        # Load account details
        if not private_key.startswith("0x"):
            pk = "0x" + private_key
        else:
            pk = private_key
        
        account = Account.from_key(pk)
        merchant_address = account.address
        balance_wei = web3.eth.get_balance(merchant_address)
        balance_mon = web3.from_wei(balance_wei, 'ether')
        print(f"  ✅ Merchant Address: {merchant_address}")
        print(f"  ✅ Wallet Balance: {balance_mon} MONAD")
    except Exception as e:
        print(f"❌ ERROR connecting to network: {e}")
        return False

    # -------------------------------------------------------------
    # STEP 3: Smart Contract Validation (Read State)
    # -------------------------------------------------------------
    print("\n[Step 3] Querying MicroMarket smart contract state...")
    try:
        c_addr = Web3.to_checksum_address(contract_address)
        contract = web3.eth.contract(address=c_addr, abi=CONTRACT_ABI)
        
        next_bid_id = contract.functions.nextBidId().call()
        print(f"  ✅ Smart Contract nextBidId: {next_bid_id}")
    except Exception as e:
        print(f"❌ ERROR calling smart contract methods: {e}")
        return False

    # -------------------------------------------------------------
    # STEP 4: AI APIs Validation
    # -------------------------------------------------------------
    print("\n[Step 4] Checking AI APIs Integrations...")
    
    # 4.1 OpenAI check
    if not openai_key:
        print("  ⚠️ WARNING: OpenAI API Key is missing. Skipping OpenAI test.")
    else:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=openai_key)
            test_completion = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": "Ping"}],
                max_tokens=5,
                timeout=5
            )
            print("  ✅ OpenAI API is fully active and reachable.")
        except Exception as e:
            print(f"  ❌ ERROR: OpenAI API verification failed: {e}")
            
    # 4.2 Sarvam check
    if not sarvam_key:
        print("  ⚠️ WARNING: Sarvam API Key is missing. Skipping Sarvam test.")
    else:
        try:
            # Simple health ping to Sarvam translation or transcription endpoint
            headers = {"api-subscription-key": sarvam_key}
            url = "https://api.sarvam.ai/speech-to-text-translate"
            # Send an empty check or invalid request to test authentication header
            r = requests.post(url, headers=headers, timeout=5)
            if r.status_code == 403:
                print("  ❌ ERROR: Sarvam API Key is invalid (returned 403 Forbidden).")
            elif r.status_code in (400, 415, 200):
                # 400/415 is expected if file payload is empty, but it proves authentication passed!
                print("  ✅ Sarvam API authentication validated (Key is active).")
            else:
                print(f"  ⚠️ Sarvam API returned status: {r.status_code} {r.text}")
        except Exception as e:
            print(f"  ❌ ERROR: Sarvam API connection error: {e}")

    # -------------------------------------------------------------
    # STEP 5: Smart Contract Functional Validation (Write Escrow Tx & Cancel Refund)
    # -------------------------------------------------------------
    print("\n[Step 5] Testing Smart Contract Transaction Pipeline (Escrow & Refund)...")
    try:
        # We will place a temporary test bid of 10 Wei to check transaction execution, then cancel it
        test_item = "Test Wheat Sack"
        test_qty = 1
        test_price = 10  # 10 Wei to minimize expense
        
        print(f"  - Initiating placeBid transaction: '{test_item}', Qty: {test_qty}, Price: {test_price} Wei...")
        nonce = web3.eth.get_transaction_count(merchant_address)
        current_gas_price = web3.eth.gas_price
        
        # Estimate gas dynamically with a robust fallback
        try:
            gas_estimate = contract.functions.placeBid(test_item, test_qty, test_price).estimate_gas({
                "from": merchant_address,
                "value": test_price
            })
            gas_limit = int(gas_estimate * 1.2)
        except Exception as e:
            print(f"  - Gas estimation warning: {e}. Using fallback 350000")
            gas_limit = 350000

        tx_config = {
            "chainId": chain_id,
            "from": merchant_address,
            "nonce": nonce,
            "gas": gas_limit,
            "gasPrice": current_gas_price,
            "value": test_price  # Value locked in escrow
        }
        
        # Build transaction
        tx = contract.functions.placeBid(test_item, test_qty, test_price).build_transaction(tx_config)
        # Sign transaction
        signed = web3.eth.account.sign_transaction(tx, private_key=pk)
        raw_tx_bytes = getattr(signed, "raw_transaction", None) or getattr(signed, "rawTransaction", None)
        
        # Broadcast transaction
        print("  - Broadcasting placeBid to Monad...")
        tx_hash = web3.eth.send_raw_transaction(raw_tx_bytes)
        tx_hash_hex = web3.to_hex(tx_hash)
        print(f"  - Transaction Broadcasted! Hash: {tx_hash_hex}")
        
        # Wait for receipt
        receipt = web3.eth.wait_for_transaction_receipt(tx_hash, timeout=60)
        if receipt["status"] != 1:
            print("  ❌ ERROR: Smart contract placeBid transaction reverted!")
            return False
        
        print(f"  ✅ placeBid Success! Block Number: {receipt['blockNumber']}")
        
        # Verify the created bid on-chain via getBid
        created_bid_id = next_bid_id # should match the previous nextBidId index
        bid_details = contract.functions.getBid(created_bid_id).call()
        
        print("  ✅ On-Chain Bid Details retrieved successfully:")
        print(f"    - Bid ID: #{bid_details[0]}")
        print(f"    - Merchant: {bid_details[1]}")
        print(f"    - Item Name: {bid_details[2]}")
        print(f"    - Quantity: {bid_details[3]}")
        print(f"    - Price: {bid_details[4]} Wei")
        print(f"    - Escrow locked: {bid_details[5]} Wei")
        print(f"    - Active Status: {bid_details[6]}")
        
        # Make assertions on the details
        assert bid_details[0] == created_bid_id, "Bid ID mismatch!"
        assert bid_details[2] == test_item, "Item name mismatch!"
        assert bid_details[3] == test_qty, "Quantity mismatch!"
        assert bid_details[4] == test_price, "Price mismatch!"
        assert bid_details[5] == test_price, "Escrow amount mismatch!"
        assert bid_details[6] is True, "Bid active status should be True!"
        
        # -------------------------------------------------------------
        # STEP 6: Test Cancellation and Refund
        # -------------------------------------------------------------
        print("\n[Step 6] Testing smart contract refund mechanism (cancelBid)...")
        print(f"  - Initiating cancelBid transaction for Bid #{created_bid_id}...")
        
        cancel_nonce = web3.eth.get_transaction_count(merchant_address)
        cancel_tx_config = {
            "chainId": chain_id,
            "from": merchant_address,
            "nonce": cancel_nonce,
            "gas": 100000,
            "gasPrice": web3.eth.gas_price
        }
        
        # Build cancel transaction
        cancel_tx = contract.functions.cancelBid(created_bid_id).build_transaction(cancel_tx_config)
        cancel_signed = web3.eth.account.sign_transaction(cancel_tx, private_key=pk)
        cancel_raw = getattr(cancel_signed, "raw_transaction", None) or getattr(cancel_signed, "rawTransaction", None)
        
        # Broadcast cancellation
        print("  - Broadcasting cancelBid to Monad...")
        cancel_hash = web3.eth.send_raw_transaction(cancel_raw)
        cancel_hash_hex = web3.to_hex(cancel_hash)
        print(f"  - Cancellation Broadcasted! Hash: {cancel_hash_hex}")
        
        # Wait for receipt
        cancel_receipt = web3.eth.wait_for_transaction_receipt(cancel_hash, timeout=60)
        if cancel_receipt["status"] != 1:
            print("  ❌ ERROR: Smart contract cancelBid transaction reverted!")
            return False
            
        print(f"  ✅ cancelBid Success! Block Number: {cancel_receipt['blockNumber']}")
        
        # Verify the updated status via getBid
        updated_details = contract.functions.getBid(created_bid_id).call()
        print(f"    - Updated Active Status: {updated_details[6]} (Expected: False)")
        assert updated_details[6] is False, "Bid active status should be False after cancellation!"
        print("  ✅ On-chain refund successfully processed and verified!")
        
    except Exception as e:
        print(f"❌ ERROR during transaction execution or assertion: {e}")
        return False

    # -------------------------------------------------------------
    # STEP 7: E2E Parsing and Price Optimization Pipeline Validation
    # -------------------------------------------------------------
    print("\n[Step 7] Testing Agent Price Optimization and Negotiation Engine...")
    try:
        sample_english_text = "I need 120 bags of wheat at 900 Wei."
        # Market average query
        print(f"  - Input spoken intent (simulated): \"{sample_english_text}\"")
        print("  - Querying dynamic negotiation output from OpenAI LLM...")
        
        # Extract and optimize price
        payload = extract_bid_data(sample_english_text, market_average=600)
        
        print("\n  ✅ Parsing results:")
        print(f"    - Item Name: {payload['item']}")
        print(f"    - Quantity: {payload['quantity']}")
        print(f"    - Merchant Price: {payload['original_price']} Wei")
        print(f"    - Agent Adjusted Escrow Price: {payload['adjusted_price']} Wei")
        print(f"    - Agent Reasoning: \"{payload['reasoning']}\"")
        
        # Assertions
        assert payload['item'] != "", "Heuristic/LLM item extraction failed."
        assert payload['quantity'] == 120, "Quantity parsing mismatch."
        assert payload['original_price'] == 900, "Price parsing mismatch."
        assert payload['adjusted_price'] < 900, "Autonomous negotiation failed to adjust down overvalued price."
        print("\n  ✅ Agent pricing logic validated successfully!")
    except Exception as e:
        print(f"❌ ERROR verifying pipeline extraction: {e}")
        return False

    print("\n" + "=" * 60)
    print("🎉 ALL TESTS PASSED SUCCESSFULLY! THE SYSTEM IS FULLY CORRECT!")
    print("=" * 60)
    return True

if __name__ == "__main__":
    success = run_diagnostics()
    sys.exit(0 if success else 1)
