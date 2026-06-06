# 🎙️ Indic Voice-to-Chain: Monad Blitz Micro-Bidding Agent

An autonomous agentic micro-bidding platform designed for the Monad blockchain. This platform enables local, non-English-speaking merchants to place secure, escrowed bids on the blockchain using their native spoken languages (e.g., Hindi). 

The platform leverages **Sarvam AI** for multilingual translation, **OpenAI Structured Outputs** for autonomous negotiation logic based on on-chain price averages, and a gas-optimized **EVM Smart Contract** on the **Monad L1 Testnet** to securely lock and refund escrowed bidding capital.

---

## 🏗️ Architecture & Pipeline Flow

The diagram below outlines the end-to-end flow of a voice bid transaction—from the merchant's vocal input to its final confirmation on the Monad blockchain:

```mermaid
graph TD
    classDef client fill:#8a2be2,stroke:#fff,stroke-width:2px,color:#fff;
    classDef backend fill:#1e90ff,stroke:#fff,stroke-width:2px,color:#fff;
    classDef ai fill:#20b2aa,stroke:#fff,stroke-width:2px,color:#fff;
    classDef blockchain fill:#ff4500,stroke:#fff,stroke-width:2px,color:#fff;

    A[Merchant Speaks Indic Voice Intent]:::client -->|Browser Microphone Capture| B[WebM Audio Data]:::client
    B -->|AudioContext & WAV Encoder| C[16-bit PCM WAV Blob]:::client
    C -->|POST /api/bid| D[FastAPI Agent Server]:::backend
    
    D -->|Step A: Translate Audio| E[Sarvam AI STT & Translate API]:::ai
    E -->|Return English Plaintext| F["'I want to buy 150 bags of rice at 850 Monad tokens'"]:::ai
    
    D -->|Step B: Fetch History| G[Read Recent BidPlaced Event Logs]:::blockchain
    H[Monad L1 Testnet]:::blockchain <-->|Query Logs & nextBidId| G
    G -->|Calculate On-chain Average| I[Average Market Price: 650 MONAD]:::backend
    
    F -->|Analyze & Optimize Price| J[OpenAI gpt-4o-mini Structured Parsing]:::ai
    I -->|Compare Bid vs Market| J
    J -->|Negotiated Outcome| K[Structured Bid JSON Payload]:::ai
    
    K -->|Step C: Sign & Submit| L[Build & Sign EVM placeBid Transaction]:::backend
    L -->|Broadcast Signed Payload| H
    H -->|Verify Block Confirmation| M[Confirmed Transaction Receipt]:::blockchain
    M -->|HTTP Response| N[Render Confirmed Bid on Glassmorphism Dashboard]:::client

    class A,B,C,N client;
    class D,I,L backend;
    class E,F,J,K ai;
    class G,H,M blockchain;
```

---

## ✨ Key Features

- 🎤 **Multilingual Voice Input:** Supports Indic voice command capture. Utilizes Sarvam AI's speech translation models (`saaras:v3`) to map spoken Hindi/regional intent into coherent English text.
- 🧠 **Autonomous AI Bidding & Negotiation:** The agent compares the merchant's requested price with the actual on-chain transaction averages. If the merchant's price is overvalued (e.g., >10% above average), the agent automatically adjusts the bid price down to save the merchant's capital.
- ⛓️ **On-Chain Escrow Locker (`MicroMarket.sol`):** A custom, gas-optimized Solidity smart contract written for Monad. Locked capital is held in escrow when a bid is placed. The contract implements custom error codes for maximum gas-efficiency.
- 💸 **Instant Refund & Cancellation:** Merchants can cancel active bids directly from the dashboard, triggering an on-chain refund that unlocks and transfers the escrowed MONAD back to their wallet.
- 💻 **Premium Glassmorphism Dashboard:** Interactive visual dashboard displaying real-time pipeline status steps, transcription logs, generated JSON payloads, transaction hashes linked to Monad Explorer, and a fully interactive Bids Board.
- ⚙️ **Robust Demo/Offline Fallbacks:** Operates seamlessly even without API keys or blockchain RPC connections, simulating the transcription, negotiation, and block receipts for live hackathon evaluations.

---

## 📁 Repository Structure

```
├── agent/
│   ├── main.py              # Main CLI execution pipeline (STT -> LLM Parser -> EVM Web3.py)
│   ├── server.py            # FastAPI backend server exposing REST endpoints
│   └── requirements.txt     # Python dependencies
├── contracts/
│   └── MicroMarket.sol      # Solidity Smart Contract for on-chain Escrow
├── scripts/
│   ├── deploy.ts            # Hardhat deployment script for the smart contract
│   └── test_pipeline.py     # Independent pipeline simulation script
├── frontend/
│   ├── src/
│   │   ├── App.tsx          # React logic, recording utilities, and UI layout
│   │   ├── App.css          # Premium neon/dark glassmorphism styling
│   │   └── main.tsx         # App entry point
│   ├── index.html
│   └── package.json         # Vite + React configs
├── hardhat.config.ts        # Hardhat configuration for compiling & deploying to Monad Testnet
├── .env.example             # Configuration template for credentials
├── .gitignore               # Configured to ignore credentials & builds (.env, node_modules, typechain)
└── README.md                # System documentation
```

---

## 🚀 Setup & Installation

### 1. Configure Environment Variables
Rename the `.env.example` file to `.env` in the root directory and update the credentials:
```bash
# AI API Keys
SARVAM_API_KEY=your_sarvam_api_key_here
OPENAI_API_KEY=your_openai_api_key_here

# Blockchain Configurations
MONAD_RPC_URL=https://testnet-rpc.monad.xyz/
PRIVATE_KEY=your_private_key_here
CONTRACT_ADDRESS=your_deployed_contract_address_here
```
*(Note: If API Keys or Blockchain parameters are missing, the project will automatically fall back to its intelligent mock/demo simulation modes).*

---

### 2. Smart Contract Deployment (Hardhat)
Install Node dependencies in the root folder, compile, and deploy the smart contract to the Monad Testnet:
```bash
# Install dependencies
npm install

# Compile contracts
npx hardhat compile

# Deploy to Monad Testnet
npx hardhat run scripts/deploy.ts --network monadTestnet
```
Take the printed deployed contract address and add it as `CONTRACT_ADDRESS` in your `.env` file.

---

### 3. Backend Agent Server Setup (Python)
Install dependencies for the FastAPI server and start the backend:
```bash
# (Optional) Create a virtual environment
python -m venv venv
# On Windows
.\venv\Scripts\activate
# On Linux/macOS
source venv/bin/activate

# Install Python requirements
pip install -r agent/requirements.txt

# Start the FastAPI server
python agent/server.py
```
The server will boot on `http://127.0.0.1:8000/`.

---

### 4. Frontend Dashboard Setup (Vite + React)
Navigate to the `frontend/` directory, install packages, and spin up the development server:
```bash
# Navigate to frontend folder
cd frontend

# Install Node modules
npm install

# Run the dev server
npm run dev
```
Open your browser and navigate to `http://localhost:8000/` (or the port specified by Vite, proxied to your FastAPI backend).

---

## ⛓️ Monad Testnet Integration Parameters

- **Network Name:** Monad Testnet
- **RPC URL:** `https://testnet-rpc.monad.xyz/`
- **Chain ID:** `10143`
- **Currency Symbol:** `MONAD`
- **Block Explorer:** `https://testnet.monadscan.com/`
