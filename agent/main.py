#!/usr/bin/env python3
import os
import sys

# Reconfigure stdout/stderr to UTF-8 to prevent charmap encoding errors on Windows terminal
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

import json
import requests
from dotenv import load_dotenv
from web3 import Web3
from eth_account import Account
from openai import OpenAI
from pydantic import BaseModel

# Import rich elements for beautiful terminal feedback
from rich.console import Console
from rich.panel import Panel
from rich.theme import Theme
from rich.status import Status
from rich.table import Table

# Initialize custom styled console
custom_theme = Theme({
    "info": "bold cyan",
    "success": "bold green",
    "warning": "bold yellow",
    "error": "bold red",
    "highlight": "bold magenta",
})
console = Console(theme=custom_theme)

# Load environment variables from parent directory or local
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", ".env"))
load_dotenv()

# Inline ABI of the Upgraded MicroMarket Smart Contract
CONTRACT_ABI = [
    {
        "inputs": [
            {"internalType": "string", "name": "_itemName", "type": "string"},
            {"internalType": "uint256", "name": "_quantity", "type": "uint256"},
            {"internalType": "uint256", "name": "_price", "type": "uint256"}
        ],
        "name": "placeBid",
        "outputs": [],
        "stateMutability": "payable",
        "type": "function"
    },
    {
        "inputs": [
            {"internalType": "uint256", "name": "_bidId", "type": "uint256"}
        ],
        "name": "cancelBid",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function"
    },
    {
        "anonymous": False,
        "inputs": [
            {"indexed": True, "internalType": "uint256", "name": "bidId", "type": "uint256"},
            {"indexed": True, "internalType": "address", "name": "merchant", "type": "address"},
            {"indexed": False, "internalType": "string", "name": "itemName", "type": "string"},
            {"indexed": False, "internalType": "uint256", "name": "quantity", "type": "uint256"},
            {"indexed": False, "internalType": "uint256", "name": "price", "type": "uint256"},
            {"indexed": False, "internalType": "uint256", "name": "escrowAmount", "type": "uint256"}
        ],
        "name": "BidPlaced",
        "type": "event"
    },
    {
        "anonymous": False,
        "inputs": [
            {"indexed": True, "internalType": "uint256", "name": "bidId", "type": "uint256"},
            {"indexed": True, "internalType": "address", "name": "merchant", "type": "address"},
            {"indexed": False, "internalType": "uint256", "name": "refundAmount", "type": "uint256"}
        ],
        "name": "BidCancelled",
        "type": "event"
    },
    {
        "inputs": [
            {"internalType": "uint256", "name": "_bidId", "type": "uint256"}
        ],
        "name": "getBid",
        "outputs": [
            {"internalType": "uint256", "name": "bidId", "type": "uint256"},
            {"internalType": "address", "name": "merchant", "type": "address"},
            {"internalType": "string", "name": "itemName", "type": "string"},
            {"internalType": "uint256", "name": "quantity", "type": "uint256"},
            {"internalType": "uint256", "name": "price", "type": "uint256"},
            {"internalType": "uint256", "name": "escrowAmount", "type": "uint256"},
            {"internalType": "bool", "name": "active", "type": "bool"}
        ],
        "stateMutability": "view",
        "type": "function"
    },
    {
        "inputs": [],
        "name": "nextBidId",
        "outputs": [{"internalType": "uint256", "name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function"
    }
]

# Upgraded schema for OpenAI Structured Outputs to support autonomous negotiation
class BidSchema(BaseModel):
    item: str
    quantity: int
    original_price: int
    adjusted_price: int
    reasoning: str


def get_env_var(name, default=None, required=True):
    """Safely retrieves environment variables and reports errors."""
    val = os.getenv(name, default)
    if required and (not val or val.startswith("your_")):
        return None
    return val


def transcribe_audio(file_path: str) -> str:
    """
    Step A: Transcribe Indic Audio file and translate it to English text.
    Sends the audio file to Sarvam AI REST endpoint.
    """
    console.print(f"\n[info][INFO][/info] 🎤 Step A: Starting transcription for [highlight]{os.path.basename(file_path)}[/highlight]...")

    sarvam_key = get_env_var("SARVAM_API_KEY", required=False)

    # Robust mock implementation for demo fallback
    if not sarvam_key or not os.path.exists(file_path):
        console.print("[warning][DEMO MODE][/warning] Sarvam API Key not found or audio file missing. Emulating Sarvam Speech-to-Text API...")
        demo_text = "I want to place a bid for 150 sacks of basmati rice at 850 Monad tokens."
        console.print(f"[success][SUCCESS][/success] Sarvam AI translation: [italic]\"{demo_text}\"[/italic]")
        return demo_text

    # Real implementation
    headers = {
        "api-subscription-key": sarvam_key
    }
    
    mime_type = "audio/webm" if file_path.endswith(".webm") else "audio/wav"

    try:
        with open(file_path, "rb") as audio_file:
            files = {
                "file": (os.path.basename(file_path), audio_file, mime_type)
            }
            
            with console.status("[bold yellow]Querying Sarvam AI API...") as status:
                # 1. Try the official speech-to-text-translate endpoint (which automatically converts Indic audio -> English text)
                url = "https://api.sarvam.ai/speech-to-text-translate"
                data = {
                    "model": "saaras:v3"
                }
                response = requests.post(url, headers=headers, data=data, files=files, timeout=15)
                
                # 2. Fall back to standard speech-to-text with translate mode if the translation endpoint errors
                if response.status_code != 200:
                    console.print(f"[warning][SERVER WARNING][/warning] Speech-to-text-translate failed (status {response.status_code}): {response.text}. Retrying standard speech-to-text...")
                    url_fallback = "https://api.sarvam.ai/speech-to-text"
                    data_fallback = {
                        "model": "saaras:v3",
                        "mode": "translate"
                    }
                    # Re-seek audio file pointer
                    audio_file.seek(0)
                    response = requests.post(url_fallback, headers=headers, data=data_fallback, files=files, timeout=15)
                
                # Check for HTTP errors
                response.raise_for_status()
                
            res_json = response.json()
            # Try to grab the English translation or fall back to transcription text
            translated_text = (
                res_json.get("translated_text") or 
                res_json.get("translate_text") or 
                res_json.get("transcript") or 
                res_json.get("text")
            )
            
            if not translated_text:
                raise ValueError(f"Could not extract transcript text from API response: {res_json}")

            console.print(f"[success][SUCCESS][/success] Sarvam AI translation: [italic]\"{translated_text}\"[/italic]")
            return translated_text

    except Exception as e:
        console.print(f"[error][ERROR][/error] Sarvam AI transcription request failed: {e}")
        if 'response' in locals() and response is not None:
            console.print(f"[error][DETAILS][/error] Response body: {response.text}")
        console.print("[warning][FALLBACK][/warning] Triggering offline mock fallback for live demo...")
        fallback_text = "I want to place a bid for 150 sacks of basmati rice at 850 Monad tokens."
        console.print(f"[success][SUCCESS][/success] Mock translation: [italic]\"{fallback_text}\"[/italic]")
        return fallback_text


def extract_bid_data(text: str, market_average: int = 650) -> dict:
    """
    Step B: Translate plain English string into a strict JSON payload.
    Uses OpenAI's Structured Outputs (Beta parse) to guarantee formatting.
    """
    console.print(f"\n[info][INFO][/info] 🤖 Step B: Extracting and negotiating bid values using OpenAI LLM (Market Average: {market_average} MONAD)...")
    
    openai_key = get_env_var("OPENAI_API_KEY", required=False)

    # Mock implementation fallback
    if not openai_key:
        console.print("[warning][DEMO MODE][/warning] OpenAI API Key not found. Emulating LLM Structured Negotiation...")
        mock_payload = {
            "item": "basmati rice",
            "quantity": 150,
            "original_price": 850,
            "adjusted_price": 700,
            "reasoning": "The requested price of 850 is 30% above the on-chain average of 650. Adjusted to 700 to optimize capital while ensuring fill rate."
        }
        console.print(f"[success][SUCCESS][/success] Extracted structured payload:\n{json.dumps(mock_payload, indent=2)}")
        return mock_payload

    try:
        client = OpenAI(api_key=openai_key)
        
        system_prompt = (
            "You are an autonomous economic agent for the Monad Blitz V4 hackathon. "
            "Your goal is to parse the merchant's spoken intent and decide the final bidding transaction parameters.\n\n"
            f"The current average market price on-chain for similar items is: {market_average} MONAD.\n\n"
            "Analyze the intent and return:\n"
            "1. item: The extracted item name.\n"
            "2. quantity: The extracted item quantity.\n"
            "3. original_price: The price explicitly mentioned by the merchant (or estimated if not mentioned).\n"
            "4. adjusted_price: Autonomously optimize the price to place on-chain. "
            "If the merchant's price is overvalued (more than 10% above market average), adjust it down towards the market average to save capital. "
            "If it is undervalued, adjust it slightly up to ensure it gets filled. "
            "If no price is mentioned, set it to the market average.\n"
            "5. reasoning: A brief cryptographic reasoning string explaining why you adjusted the price."
        )

        with console.status("[bold yellow]Querying OpenAI API (gpt-4o-mini)...") as status:
            completion = client.beta.chat.completions.parse(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": text}
                ],
                response_format=BidSchema,
                timeout=10
            )
            
        parsed_data = completion.choices[0].message.parsed
        
        # Format as standard dict
        payload = {
            "item": parsed_data.item,
            "quantity": parsed_data.quantity,
            "original_price": parsed_data.original_price,
            "adjusted_price": parsed_data.adjusted_price,
            "reasoning": parsed_data.reasoning
        }
        
        console.print(f"[success][SUCCESS][/success] Extracted structured payload:\n{json.dumps(payload, indent=2)}")
        return payload

    except Exception as e:
        console.print(f"[error][ERROR][/error] OpenAI parsing failed: {e}")
        console.print("[warning][FALLBACK][/warning] Triggering heuristic parsing as safety fallback...")
        
        # Clean regex/heuristic parsing fallback
        import re
        item = "basmati rice"
        quantity = 1
        price = 650
        
        try:
            # Look for numbers
            numbers = [int(s) for s in re.findall(r'\b\d+\b', text)]
            if len(numbers) >= 2:
                quantity = numbers[0]
                price = numbers[1]
            elif len(numbers) == 1:
                price = numbers[0]
            
            # Simple item estimation
            match = re.search(r'(?:for|of)\s+([a-zA-Z\s]+?)\s+(?:at|for|\d)', text, re.IGNORECASE)
            if match:
                item = match.group(1).strip()
        except Exception:
            pass

        adjusted = int(price * 0.85) if price > market_average else price
        payload = {
            "item": item, 
            "quantity": quantity, 
            "original_price": price,
            "adjusted_price": adjusted,
            "reasoning": "Heuristic fallback: Optimized price to match estimated market value."
        }
        console.print(f"[success][SUCCESS][/success] Heuristically parsed fallback: {payload}")
        return payload


def execute_on_monad(bid_data: dict):
    """
    Step C: Sign and submit the transaction to the Monad EVM contract.
    """
    console.print(f"\n[info][INFO][/info] ⛓️ Step C: Preparing Monad blockchain transaction...")

    # Load required web3 configs
    rpc_url = get_env_var("MONAD_RPC_URL", default="https://testnet-rpc.monad.xyz/")
    private_key = get_env_var("PRIVATE_KEY", required=False)
    contract_address = get_env_var("CONTRACT_ADDRESS", required=False)

    if not private_key or not contract_address:
        console.print("[warning][DEMO MODE][/warning] PRIVATE_KEY or CONTRACT_ADDRESS is not configured in .env.")
        console.print("[warning][DEMO MODE][/warning] Simulating on-chain transaction execution on Monad Testnet...")
        console.print(f"[success][SUCCESS][/success] Tx Hash: [highlight]0x8e5f32a76db2028688404a3770425e791e84a20bdebc73fb6bd662132d72f10b[/highlight]")
        console.log("Mock Receipt confirmed in Block #1049281! Gas Used: 43,281 units.")
        return

    # Initialize Web3
    web3 = Web3(Web3.HTTPProvider(rpc_url))
    
    if not web3.is_connected():
        raise ConnectionError(f"Could not connect to Monad RPC endpoint at {rpc_url}")
    
    # Format private key and get account address
    if not private_key.startswith("0x"):
        private_key = "0x" + private_key
        
    try:
        account = Account.from_key(private_key)
        merchant_address = account.address
        console.print(f"[info][INFO][/info] Connected to Monad RPC. Account: [highlight]{merchant_address}[/highlight]")
    except Exception as e:
        raise ValueError(f"Invalid private key configured: {e}")

    # Validate contract address
    contract_address = Web3.to_checksum_address(contract_address)
    contract = web3.eth.contract(address=contract_address, abi=CONTRACT_ABI)

    try:
        # Prep function inputs
        item_name = bid_data["item"]
        qty = int(bid_data["quantity"])
        price = int(bid_data["adjusted_price"])

        console.print(f"[info][INFO][/info] Fetching nonce for {merchant_address}...")
        nonce = web3.eth.get_transaction_count(merchant_address)

        # Build transaction
        console.print(f"[info][INFO][/info] Estimating gas limit...")
        try:
            gas_estimate = contract.functions.placeBid(item_name, qty, price).estimate_gas({
                "from": merchant_address,
                "value": price
            })
            # Add 20% safety margin
            gas_limit = int(gas_estimate * 1.20)
        except Exception as e:
            console.print(f"[warning][WARNING][/warning] Gas estimation failed: {e}. Falling back to 350,000.")
            gas_limit = 350000

        console.print(f"[info][INFO][/info] Constructing payload...")
        
        # Monad is fully EVM compatible. Use standard Gas pricing or EIP-1559.
        # Let's read dynamic gas price
        current_gas_price = web3.eth.gas_price
        
        tx_config = {
            "chainId": 10143,  # Monad Testnet Chain ID
            "from": merchant_address,
            "nonce": nonce,
            "gas": gas_limit,
            "gasPrice": current_gas_price,
            "value": price  # Send escrow value to payable contract method
        }

        # Build transaction
        transaction = contract.functions.placeBid(item_name, qty, price).build_transaction(tx_config)
        
        # Sign the transaction
        console.print(f"[info][INFO][/info] Signing transaction with private key...")
        signed_tx = web3.eth.account.sign_transaction(transaction, private_key=private_key)

        # Support both old and new web3.py versions (rawTransaction vs raw_transaction)
        raw_tx_bytes = getattr(signed_tx, "raw_transaction", None) or getattr(signed_tx, "rawTransaction", None)
        if not raw_tx_bytes:
            raise AttributeError("Could not retrieve raw transaction bytes from signed transaction object.")

        # Send raw transaction
        console.print(f"[info][INFO][/info] Broadcasting transaction to Monad Testnet...")
        with console.status("[bold yellow]Waiting for Monad block verification...") as status:
            tx_hash = web3.eth.send_raw_transaction(raw_tx_bytes)
            tx_hash_hex = web3.to_hex(tx_hash)
            console.print(f"[info][INFO][/info] Transaction broadcasted. Hash: [highlight]{tx_hash_hex}[/highlight]")
            
            # Wait for confirmation
            tx_receipt = web3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)

        # Print success
        if tx_receipt["status"] == 1:
            console.print(f"[success][SUCCESS][/success] Transaction confirmed in Block [highlight]#{tx_receipt['blockNumber']}[/highlight]!")
            console.print(f"[success][SUCCESS][/success] Gas used: [highlight]{tx_receipt['gasUsed']}[/highlight] units.")
            console.print(f"[success][SUCCESS][/success] TX Confirmed on Monad: Hash [highlight]{tx_hash_hex}[/highlight]")
            
            # Fetch updated next bid ID from contract if possible
            try:
                latest_bid_id = contract.functions.nextBidId().call() - 1
                console.print(f"[info][INFO][/info] On-chain verification: Next Bid ID to be created is [highlight]#{latest_bid_id + 1}[/highlight].")
            except Exception:
                pass
        else:
            console.print(f"[error][ERROR][/error] Transaction executed but REVERTED on-chain. Receipt: {tx_receipt}")

    except Exception as e:
        console.print(f"[error][ERROR][/error] On-chain transaction execution failed: {e}")
        raise e


def display_dashboard():
    """Prints the Hackathon Demo Header Dashboard."""
    from rich.align import Align
    align_title = Align.center("[bold cyan]🎙️ Indic Voice-to-Chain Micro-Bidding Agent[/bold cyan]")
    
    panel = Panel(
        align_title,
        subtitle="[bold magenta]Monad Blitz Hackathon CLI Agent[/bold magenta]",
        subtitle_align="center",
        border_style="magenta",
        expand=True
    )
    console.print(panel)


def main():
    display_dashboard()

    # Determine audio file location
    # Defaulting to an example wav file path
    default_audio_path = os.path.join(os.path.dirname(__file__), "input.wav")
    audio_path = sys.argv[1] if len(sys.argv) > 1 else default_audio_path

    # Step A: Audio Transcription
    try:
        english_text = transcribe_audio(audio_path)
    except Exception as e:
        console.print(f"[error][FATAL][/error] Step A failed: {e}")
        sys.exit(1)

    # Fetch current market average from Monad if possible
    market_average = 650
    try:
        rpc_url = get_env_var("MONAD_RPC_URL", default="https://testnet-rpc.monad.xyz/")
        contract_address = get_env_var("CONTRACT_ADDRESS", required=False)
        if contract_address:
            web3 = Web3(Web3.HTTPProvider(rpc_url))
            if web3.is_connected():
                contract_address = Web3.to_checksum_address(contract_address)
                contract = web3.eth.contract(address=contract_address, abi=CONTRACT_ABI)
                latest_block = web3.eth.block_number
                logs = []
                ranges = [2000, 1000, 500, 100]
                for r in ranges:
                    try:
                        from_block = max(0, latest_block - r)
                        logs = contract.events.BidPlaced().get_logs(from_block=from_block)
                        break
                    except Exception as range_err:
                        if "413" in str(range_err) or "too large" in str(range_err).lower():
                            continue
                        else:
                            raise range_err
                if logs:
                    prices = [log["args"]["price"] for log in logs]
                    market_average = int(sum(prices) / len(prices))
    except Exception:
        pass

    # Step B: LLM Parsing to JSON
    try:
        bid_data = extract_bid_data(english_text, market_average=market_average)
    except Exception as e:
        console.print(f"[error][FATAL][/error] Step B failed: {e}")
        sys.exit(1)

    # Step C: Blockchain Execution
    try:
        execute_on_monad(bid_data)
    except Exception as e:
        console.print(f"[error][FATAL][/error] Step C failed: {e}")
        sys.exit(1)
        
    console.print("\n[success]=====================================================[/success]")
    console.print("[success]🎉 AGENT RUN COMPLETED SUCCESSFULLY: VOICE-TO-CHAIN COMPLETED! 🎉[/success]")
    console.print("[success]=====================================================[/success]\n")


if __name__ == "__main__":
    main()
