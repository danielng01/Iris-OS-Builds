
import express from 'express';
import cors from 'cors';
import os from 'node:os';

import { Readable } from 'node:stream';
import { pipeline } from 'node:stream/promises';
import { execFileSync } from 'node:child_process';

import {
    paymentMiddleware,
    x402ResourceServer
} from '@x402/express';

import {
    HTTPFacilitatorClient
} from '@x402/core/server';

import {
    ExactEvmScheme as ServerScheme
} from '@x402/evm/exact/server';

import {
    ExactEvmScheme as ClientScheme
} from '@x402/evm/exact/client';

import {
    x402Client,
    wrapFetchWithPayment
} from '@x402/fetch';

import { privateKeyToAccount } from 'viem/accounts';
import { isAddress, parseUnits, formatUnits } from 'viem';

// ========================================
// CONFIGURATION
// ========================================

const PORT = Number(process.env.PORT || 11436);

const OLLAMA = 'http://127.0.0.1:11434';

const NETWORK = 'eip155:42161';

const USDC = '0xaf88d065e77c8cC2239327C5EDb3A432268e5831';

const WALLET = process.env.BITLLAMA_WALLET || '';

const PRICE = process.env.BITLLAMA_PRICE || '0.01';

const FACILITATOR =
    process.env.BITLLAMA_FACILITATOR ||
    'https://facilitator.payai.network';

const MAX_PARALLEL = 2;
const MAX_OUTPUT = 2048;
const MAX_CONTEXT = 4096;

let activeRequests = 0;
let completedRequests = 0;
let generatedTokens = 0;

const startedAt = Date.now();

// ========================================
// GPU INFORMATION
// ========================================

function getGPU() {
    try {
        return execFileSync('nvidia-smi', [
            '--query-gpu=name,memory.total,memory.used,utilization.gpu,temperature.gpu',
            '--format=csv,noheader,nounits'
        ], {
            encoding: 'utf8',
            timeout: 2000,
            windowsHide: true
        }).trim().split('\n').map(line => {

            const parts = line.split(',').map(x => x.trim());

            return {
                name: parts[0],
                vram_total_mb: Number(parts[1]),
                vram_used_mb: Number(parts[2]),
                utilization: Number(parts[3]),
                temperature: Number(parts[4])
            };
        });

    } catch {
        return [];
    }
}

// ========================================
// OLLAMA MODELS
// ========================================

async function getModels() {

    const response = await fetch(OLLAMA + '/api/tags', {
        signal: AbortSignal.timeout(5000)
    });

    if (!response.ok) {
        throw new Error('Ollama unavailable');
    }

    return (await response.json()).models || [];
}

// ========================================
// SERVER MODE
// ========================================

async function startServer() {

    if (!isAddress(WALLET)) {
        throw new Error('You need to set BITLLAMA_WALLET with real Ethereum address');
    }

    if (parseUnits(PRICE, 6) <= 0n) {
        throw new Error('Invalid price');
    }

    const app = express();

    app.disable('x-powered-by');

    app.use(cors({
        origin: '*',
        methods: ['GET', 'POST', 'OPTIONS'],
        allowedHeaders: [
            'Content-Type',
            'Payment-Signature'
        ],
        exposedHeaders: [
            'Payment-Required',
            'Payment-Response'
        ]
    }));

    app.use(express.json({
        limit: '2mb'
    }));

    // ------------------------------------
    // FREE DISCOVERY ENDPOINTS
    // ------------------------------------

    app.get('/', (req, res) => {

        res.json({
            name: 'Bitllama',
            version: '0.1.0',
            protocol: 'x402',
            network: NETWORK,
            currency: 'USDC',
            wallet: WALLET,
            price: PRICE,
            endpoints: [
                '/api/tags',
                '/api/pricing',
                '/api/hardware',
                '/api/status',
                '/api/chat'
            ]
        });
    });

    app.get('/api/tags', async (req, res) => {
        try {
            res.json({
                models: await getModels()
            });
        } catch {
            res.status(503).json({
                error: 'Ollama unavailable'
            });
        }
    });

    app.get('/api/pricing', (req, res) => {

        res.json({
            protocol: 'x402',
            scheme: 'exact',
            network: NETWORK,
            asset: USDC,
            payTo: WALLET,
            price_per_request: PRICE,
            decimals: 6,
            currency: 'USDC',
            max_output_tokens: MAX_OUTPUT,
            max_context: MAX_CONTEXT
        });
    });

    app.get('/api/hardware', (req, res) => {

        res.json({
            cpu: os.cpus()[0]?.model,
            cores: os.cpus().length,
            ram_total: os.totalmem(),
            ram_free: os.freemem(),
            gpu: getGPU()
        });
    });

    app.get('/api/status', (req, res) => {

        res.json({
            online: true,
            active_requests: activeRequests,
            completed_requests: completedRequests,
            generated_tokens: generatedTokens,
            max_parallel: MAX_PARALLEL,
            uptime_seconds: Math.floor(
                (Date.now() - startedAt) / 1000
            )
        });
    });

    // ------------------------------------
    // VALIDATE BEFORE PAYMENT
    // ------------------------------------

    const paths = [
        '/api/chat',
        '/api/generate',
        '/v1/chat/completions'
    ];

    app.post(paths, async (req, res, next) => {

        if (activeRequests >= MAX_PARALLEL) {
            return res.status(429).json({
                error: 'GPU busy'
            });
        }

        const body = req.body;

        if (!body || typeof body.model !== 'string') {
            return res.status(400).json({
                error: 'Model required'
            });
        }

        try {
            const models = await getModels();

            if (!models.some(m =>
                m.name === body.model ||
                m.model === body.model
            )) {
                return res.status(400).json({
                    error: 'Model not available'
                });
            }
        } catch {
            return res.status(503).json({
                error: 'Ollama offline'
            });
        }

        if (req.path === '/api/generate') {
            if (typeof body.prompt !== 'string') {
                return res.status(400).json({
                    error: 'Prompt required'
                });
            }
        } else if (!Array.isArray(body.messages)) {
            return res.status(400).json({
                error: 'Messages required'
            });
        }

        next();
    });

    // ------------------------------------
    // X402 PAYMENT SERVER
    // ------------------------------------

    const facilitatorClient =
        new HTTPFacilitatorClient({
            url: FACILITATOR
        });

    const server = new x402ResourceServer(
        facilitatorClient
    ).register(
        NETWORK,
        new ServerScheme()
    );

    const routes = {};

    for (const path of paths) {

        routes['POST ' + path] = {

            accepts: {
                scheme: 'exact',
                network: NETWORK,
                payTo: WALLET,
                price: {
                    amount: parseUnits(PRICE, 6).toString(),
                    asset: USDC,
                    extra: {
                        name: 'USD Coin',
                        version: '2',
                        assetTransferMethod: 'eip3009'
                    }
                }
            },

            description: 'Bitllama GPU inference',

            mimeType: 'application/json'
        };
    }

    app.use(paymentMiddleware(routes, server));

    // ------------------------------------
    // OLLAMA PROXY
    // ------------------------------------

    app.post(paths, async (req, res) => {

        if (activeRequests >= MAX_PARALLEL) {
            return res.status(429).json({
                error: 'GPU busy'
            });
        }

        activeRequests++;

        const controller = new AbortController();

        const timeout = setTimeout(
            () => controller.abort(),
            180000
        );

        res.on('close', () => {
            if (!res.writableEnded) controller.abort();
        });

        const start = Date.now();

        try {

            const source = req.body;

            const body = {
                model: source.model,
                stream: false
            };

            if (req.path === '/api/generate') {
                body.prompt = source.prompt;
            } else {
                body.messages = source.messages.map(m => ({
                    role: m.role,
                    content: m.content
                }));
            }

            if (req.path === '/v1/chat/completions') {

                body.max_tokens = MAX_OUTPUT;

            } else {

                body.options = {
                    num_predict: MAX_OUTPUT,
                    num_ctx: MAX_CONTEXT
                };

                body.keep_alive = '5m';
            }

            const response = await fetch(
                OLLAMA + req.path,
                {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify(body),
                    signal: controller.signal
                }
            );

            const result = await response.json();

            if (response.ok) {

                completedRequests++;

                const tokens =
                    result.eval_count ||
                    result.usage?.completion_tokens ||
                    0;

                generatedTokens += tokens;

                console.log('[INFERENCE]', {
                    model: body.model,
                    tokens: tokens,
                    duration_ms: Date.now() - start,
                    listed_price_usdc: PRICE
                });
            }

            res.status(response.status).json(result);

        } catch (error) {

            if (!res.headersSent) {
                res.status(502).json({
                    error: 'Inference failed'
                });
            }

        } finally {

            clearTimeout(timeout);
            activeRequests--;
        }
    });

    // Deny all other Ollama endpoints.

    app.use((req, res) => {
        res.status(404).json({
            error: 'Endpoint not available'
        });
    });

    app.listen(PORT, '0.0.0.0', () => {

        console.log('');
        console.log('==============================');
        console.log(' BITLLAMA GPU NODE');
        console.log('==============================');
        console.log('Port:        ' + PORT);
        console.log('Ollama:      ' + OLLAMA);
        console.log('Network:     Arbitrum One');
        console.log('Wallet:      ' + WALLET);
        console.log('Price:       ' + PRICE + ' USDC');
        console.log('Facilitator: ' + FACILITATOR);
        console.log('==============================');
    });
}

// ========================================
// CLIENT MODE
// ========================================

async function startClient() {

    const key = process.env.BITLLAMA_PRIVATE_KEY;

    const peer = process.argv[3];
    const model = process.argv[4];
    const prompt = process.argv.slice(5).join(' ');

	if (!key) {
		throw new Error(
			'[WALLET_MISSING] BITLLAMA_PRIVATE_KEY is not configured.'
		);
	}

	if (!/^0x[0-9a-fA-F]{64}$/.test(key)) {
		throw new Error(
			'[WALLET_INVALID] Private key must contain 0x and 64 hex characters.'
		);
	}

	if (!peer) {
		throw new Error(
			'[PEER_MISSING] Remote GPU server URL is required.'
		);
	}

	try {
		const url = new URL(peer);

		if (!['http:', 'https:'].includes(url.protocol)) {
			throw new Error('Unsupported protocol');
		}
	} catch {
		throw new Error(
			'[PEER_INVALID] Invalid GPU server URL: ' + peer
		);
	}

	if (!model) {
		throw new Error(
			'[MODEL_MISSING] No Ollama model specified.'
		);
	}

	if (!prompt || !prompt.trim()) {
		throw new Error(
			'[PROMPT_EMPTY] Prompt cannot be empty.'
		);
	}

	console.log('[OK] Client arguments validated.');
	console.log('[INFO] GPU server: ' + peer);
	console.log('[INFO] Model: ' + model);
	console.log('[INFO] Prompt length: ' + prompt.length);

    const url = new URL('/api/chat', peer);

    if (
        url.protocol !== 'https:' &&
        !['localhost', '127.0.0.1'].includes(url.hostname)
    ) {
        throw new Error('HTTPS required for remote peers');
    }

    const account = privateKeyToAccount(key);

    const maxPayment = parseUnits(
        process.env.BITLLAMA_MAX_PAYMENT || '0.01',
        6
    );

    const client = new x402Client();

    client.register(
        NETWORK,
        new ClientScheme(account)
    );

    client.registerPolicy((version, requirements) => {

        return requirements.filter(r =>
            r.network === NETWORK &&
            r.scheme === 'exact' &&
            r.asset.toLowerCase() === USDC.toLowerCase() &&
            BigInt(r.amount) > 0n &&
            BigInt(r.amount) <= maxPayment
        );
    });

    const paidFetch = wrapFetchWithPayment(
        fetch,
        client
    );

    console.log('Peer: ' + peer);
    console.log('Model: ' + model);
    console.log('Payer: ' + account.address);
    console.log(
        'Maximum payment: ' +
        formatUnits(maxPayment, 6) +
        ' USDC'
    );

    const response = await paidFetch(
        url.toString(),
        {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                model: model,
                messages: [{
                    role: 'user',
                    content: prompt
                }],
                stream: false
            })
        }
    );

    if (!response.ok) {

        throw new Error(
            'HTTP ' + response.status + ': ' +
            await response.text()
        );
    }

    const result = await response.json();

    console.log('');
    console.log(result.message?.content || result.response);
    console.log('');
    console.log('Output tokens:', result.eval_count);
    console.log('Input tokens:', result.prompt_eval_count);

    console.log(
        'Payment response:',
        response.headers.get('Payment-Response')
    );
	
	const paymentHeader = response.headers.get('Payment-Response');

	if (paymentHeader) {
		try {
			const payment = JSON.parse(
				Buffer.from(paymentHeader, 'base64').toString('utf8')
			);

			console.log('');
			console.log('========== PAYMENT ==========');
			console.log('Success:', payment.success);
			console.log('Payer:', payment.payer);
			console.log('Network:', payment.network);
			console.log('Transaction:', payment.transaction);
			console.log(
				'Explorer: https://arbiscan.io/tx/' +
				payment.transaction
			);
			console.log('=============================');
		} catch (error) {
			console.error('[PAYMENT_DECODE_ERROR]', error.message);
		}
	} else {
		console.warn('[WARNING] No payment confirmation received.');
	}
}

// ========================================
// ENTRY POINT
// ========================================

const mode = process.argv[2] || 'server';

try {

    if (mode === 'server') {

        await startServer();

    } else if (mode === 'client') {

        await startClient();

    } else {

        throw new Error('Use server or client');
    }

} catch (error) {

    console.error(error.message);
    process.exit(1);
}
