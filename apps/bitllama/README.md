
<p align="center">
  <img src="https://bitllama.app/bitllama.png" width="160" alt="Bitllama Logo">
</p>

<h1 align="center">Bitllama</h1>

<p align="center">
  <strong>AI without borders.</strong>
</p>

<p align="center">
  A decentralized peer-to-peer marketplace for AI inference.
  <br>
  Your GPU. Your price. Your rules.
</p>

<p align="center">
  <a href="https://bitllama.app">
    <img src="https://img.shields.io/badge/Website-bitllama.app-000000?style=for-the-badge">
  </a>
  <a href="https://ollama.com">
    <img src="https://img.shields.io/badge/Powered%20by-Ollama-white?style=for-the-badge">
  </a>
  <a href="https://www.x402.org">
    <img src="https://img.shields.io/badge/Payments-x402-blue?style=for-the-badge">
  </a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Version-0.0.2-blue">
  <img src="https://img.shields.io/badge/Status-Early%20Development-orange">
  <img src="https://img.shields.io/badge/Network-Peer--to--Peer-green">
  <img src="https://img.shields.io/badge/Currency-USDC-2775CA">
  <img src="https://img.shields.io/badge/Blockchain-Arbitrum-28A0F0">
</p>

---

## What is Bitllama?

Bitllama is a peer-to-peer AI inference marketplace designed to connect people who need AI computing power with people who own GPUs.

Instead of relying exclusively on centralized AI providers, users can run AI models on independently operated computers around the world.

Anyone with compatible hardware can become an AI provider and receive payments for processing inference requests.

## Features

- Peer-to-peer AI inference
- Monetize your existing GPU
- Set your own price per request
- Choose which AI models to provide
- Powered by Ollama
- Native HTTP payments through x402
- USDC payments on Arbitrum One
- Direct payments to provider wallets
- No Bitllama-held customer balance
- Global connectivity through Cloudflare Tunnel
- Independently operated AI nodes

## How it works

```mermaid
flowchart LR
    A[AI Consumer] -->|AI Request| B[Bitllama Node]
    B -->|HTTP 402| A
    A -->|Signed USDC Payment| B
    B --> C[Ollama]
    C --> D[GPU]
    D -->|Inference| B
    B -->|AI Response| A
```

1. An AI consumer connects to a Bitllama provider.
2. The provider returns a payment requirement.
3. The consumer authorizes a USDC payment.
4. The provider processes the request using Ollama.
5. The AI response is returned to the consumer.

## Get started

### Requirements

- Windows
- Node.js
- Ollama for GPU providers
- Compatible CPU or GPU
- Internet connection
- Ethereum-compatible wallet
- USDC on Arbitrum One for paid requests

### Download Bitllama

[![Download Bitllama](https://img.shields.io/badge/Download-Bitllama-2EA44F?style=for-the-badge&logo=github)](https://bitllama.app/#get-started)

Extract the downloaded package and open a terminal inside the folder.

Install the dependencies:

```bash
npm ci
```

## Earn money with your GPU

Turn your computer into an independent AI inference provider.

Install Ollama:

https://ollama.com/download

Download an AI model:

```bash
ollama pull smollm2:360m
```

Start the Bitllama provider:

```bat
earn_money.bat
```

Configure your receiving wallet, model and price per request.

You control:

- Your hardware
- Your models
- Your pricing
- Your availability
- Your earnings

### Make your GPU accessible worldwide

Install Cloudflare Tunnel:

```powershell
winget install Cloudflare.cloudflared
```

Start a tunnel:

```bash
cloudflared tunnel --url http://localhost:11436
```

Cloudflare will generate a public HTTPS endpoint that you can share with AI consumers.

No public IP address or port forwarding is required.

## Pay for GPU access

Access AI models hosted by independent providers.

Configure your payment wallet:

```bat
set_private_key_for_payments.bat
```

Start the Bitllama client:

```bat
pay_for_gpu.bat
```

Select a provider, choose a model, configure your maximum payment and send an AI request.

## Potential GPU earnings

GPU providers can independently determine their price per inference request.

The following example assumes a price of $0.01 per request.

| Requests per day | Daily revenue | Monthly revenue |
|-----------------:|--------------:|----------------:|
| 100              | $1            | $30             |
| 1,000            | $10           | $300            |
| 5,000            | $50           | $1,500          |
| 10,000           | $100          | $3,000          |
| 50,000           | $500          | $15,000         |

These are illustrative gross revenue estimates based on a 30-day month, excluding electricity, hardware, network and transaction costs. Demand and earnings are not guaranteed.

## Technology stack

| Technology | Purpose |
|------------|---------|
| Node.js | Bitllama runtime |
| Ollama | AI model inference |
| x402 | HTTP-native payments |
| USDC | Payment currency |
| Arbitrum One | Payment settlement |
| Cloudflare Tunnel | Global connectivity |

## Security

- Never share your wallet private key.
- Use a dedicated low-balance wallet for testing.
- Always verify payment limits before sending requests.
- Never expose the raw Ollama API directly to the internet.
- Verify payment enforcement before exposing a provider.
- Review all scripts before executing them.

## Roadmap

- [x] Basic AI inference provider
- [x] Bitllama client
- [x] Ollama integration
- [x] Windows setup scripts
- [ ] Automated peer discovery
- [ ] Public GPU marketplace
- [ ] Provider reputation system
- [ ] Automatic provider selection
- [ ] GPU performance benchmarking
- [ ] Linux and macOS setup packages
- [ ] Desktop application
- [ ] Decentralized model discovery

## Vision

Artificial intelligence should not be controlled exclusively by a handful of corporations.

Millions of computers around the world have unused computing power. Bitllama aims to connect these machines into an open, independent AI computing network.

A network where anyone can provide intelligence, anyone can access intelligence, and anyone can participate in the AI economy.

**Compute belongs to everyone.**

## Project status

Bitllama is currently in early development.

The software is experimental and should not be considered production-ready.

Contributions, testing, feedback and new ideas are welcome.

## Links

- Website: https://bitllama.app
- Ollama: https://ollama.com
- x402: https://www.x402.org
- Arbitrum: https://arbitrum.io

---

<p align="center">
  <img src="https://bitllama.app/bitllama.png" width="60">
</p>

<p align="center">
  <strong>Bitllama — AI without borders.</strong>
  <br>
  Independent compute. Open protocols.
</p>

<p align="center">
  <a href="https://bitllama.app">
    <img src="https://img.shields.io/badge/Join%20the%20network-Bitllama.app-black?style=for-the-badge">
  </a>
</p>
