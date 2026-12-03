# Bitllama
## A Decentralized Network for Distributed AI Computing

**Technical Whitepaper — Version 0.1**  
December 2026  
Website: https://bitllama.app  
Source code: https://github.com/danielng01/Iris-OS-Builds/tree/master/apps/bitllama

---

## Abstract

Artificial intelligence is increasingly dependent on expensive computational infrastructure controlled by a small number of corporations. Meanwhile, millions of consumer graphics cards around the world remain underutilized.

Bitllama proposes a decentralized computational marketplace that connects independently owned GPUs into a global network for artificial intelligence inference, distributed model execution, training, and general-purpose computational workloads.

Participants contribute their existing hardware and receive financial compensation for completed computational tasks. Consumers gain access to computational resources without purchasing expensive hardware or relying exclusively on centralized cloud providers.

By introducing distributed inference and dynamic GPU clustering, Bitllama aims to enable multiple independent computers to collectively execute artificial intelligence models that exceed the memory capacity of any individual participating device.

The long-term objective is to transform idle computational resources into an accessible, permissionless, and economically sustainable global AI infrastructure.

## 1. Introduction

The development of artificial intelligence has created unprecedented demand for computational resources.

Modern large language models require substantial amounts of video memory, specialized hardware, and electrical energy. Access to these resources is increasingly concentrated among organizations capable of investing billions of dollars in data centers.

At the same time, millions of individuals already own capable graphics cards used for gaming, software development, rendering, and personal computing.

These devices frequently remain idle.

Bitllama seeks to connect this unused computational capacity through an open marketplace where computational power becomes a tradable resource.

Instead of constructing new centralized data centers, Bitllama proposes utilizing infrastructure that already exists.

## 2. Core Principles

Bitllama is designed around six fundamental principles:

- **Decentralization:** Computational resources are owned and operated by independent participants.
- **Open participation:** Anyone with compatible hardware can contribute computational capacity.
- **Economic incentives:** Hardware providers receive compensation for completed workloads.
- **Hardware independence:** The network aims to support different GPU manufacturers, architectures, and operating systems.
- **Transparency:** Network protocols, pricing mechanisms, and scheduling logic should be publicly inspectable.
- **Computational sovereignty:** Users should have alternatives to centralized AI infrastructure providers.

## 3. Network Architecture

The Bitllama network consists of five primary components.

### 3.1. Computational Nodes

A computational node is an independently operated computer that contributes resources to the network.

Each node may advertise:

- GPU manufacturer and architecture
- Available video memory
- Available system memory
- Supported AI models
- Inference performance
- Network latency and bandwidth
- Computational pricing
- Availability
- Historical reliability

Nodes can participate using existing consumer hardware, professional workstations, or dedicated servers.

### 3.2. Clients

Clients submit computational workloads to the network.

A client may be an individual user, an application, an AI agent, a business, or another automated system.

Each request specifies the desired model or workload, computational requirements, maximum acceptable price, and optional performance constraints.

### 3.3. Network Scheduler

The scheduler identifies suitable computational nodes for incoming workloads.

Its decisions may consider:

- Available computational capacity
- Model compatibility
- Available VRAM
- Price
- Geographic proximity
- Network latency
- Node reliability
- Expected execution time

The scheduler may assign a workload to a single node or dynamically assemble a cluster of multiple independent nodes.

The long-term design should allow multiple independent schedulers rather than requiring a single centralized scheduling authority.

### 3.4. Distributed Execution Layer

The distributed execution layer coordinates computational workloads across participating devices.

Different execution backends may be used depending on the nature of the task.

Potential integrations include Ollama, llama.cpp, Petals, and other open-source distributed computing frameworks.

### 3.5. Payment Protocol

The payment protocol facilitates financial transactions between computational consumers and hardware providers.

Payments may be calculated according to completed requests, generated tokens, execution time, computational contribution, or other measurable resources.

The protocol should support workloads involving both individual nodes and multi-node clusters.

## 4. Distributed GPU Clustering

One of the proposed capabilities of Bitllama is the dynamic aggregation of independently owned GPUs.

Consider four participants, each operating an NVIDIA RTX 3060 with 12 GB of video memory.

| Node | Hardware | Physical VRAM |
|---|---|---:|
| Node A | RTX 3060 | 12 GB |
| Node B | RTX 3060 | 12 GB |
| Node C | RTX 3060 | 12 GB |
| Node D | RTX 3060 | 12 GB |
| **Total** | **4 GPUs** | **48 GB** |

Although no individual participant possesses sufficient memory to execute certain large language models, their combined resources may support distributed execution of larger models.

The model is divided into computational segments, with each participant responsible for executing a portion of the neural network.

Intermediate computational results are transmitted between participating nodes.

The aggregated memory is not equivalent to a single physical GPU. Communication overhead, runtime memory requirements, hardware differences, and network latency reduce effective capacity and performance.

Nevertheless, distributed execution enables computational capabilities that would otherwise be inaccessible to individual participants.

## 5. Computational Parallelism

Bitllama proposes supporting several forms of distributed computation.

### 5.1. Data Parallelism

Multiple nodes execute independent workloads simultaneously.

Each node may operate a complete copy of an AI model and process separate user requests.

This approach is particularly suitable for geographically distributed infrastructure because communication requirements between nodes are minimal.

Primary applications include:

- Large-scale AI inference
- Synthetic dataset generation
- Document processing
- Image generation
- Batch classification
- Embedding generation

### 5.2. Pipeline Parallelism

A neural network is divided into sequential stages.

Different nodes execute different groups of model layers. Intermediate activations are transmitted between stages until the computation is completed.

Pipeline parallelism allows models to exceed the memory capacity of individual devices.

This is a proposed foundation for distributed large language model execution within Bitllama.

### 5.3. Tensor Parallelism

Individual mathematical operations are distributed across multiple GPUs.

Tensor parallelism requires frequent communication between participating devices and is therefore generally better suited to high-bandwidth, low-latency environments.

Bitllama may support tensor parallelism within geographically concentrated clusters or local networks.

### 5.4. Expert Parallelism

Mixture-of-Experts models contain specialized computational components that are selectively activated.

Different experts could potentially be hosted by different participating nodes.

This approach may allow the network to execute large sparse models without requiring every participant to store the complete model.

Its feasibility depends on model architecture, routing requirements, and communication overhead.

### 5.5. Distributed Training

Bitllama may eventually support collaborative training and fine-tuning of artificial intelligence models.

Traditional distributed training requires substantial synchronization bandwidth.

Consequently, early implementations should prioritize workloads with limited synchronization requirements, such as independent fine-tuning experiments, synthetic data generation, and research into communication-efficient training methods.

## 6. Dynamic Cluster Formation

Bitllama does not require every participating GPU to contribute to the same workload.

Instead, the network can dynamically construct temporary computational clusters according to demand.

For example, a network containing 1,000 GPUs could allocate:

| Workload | Allocated GPUs |
|---|---:|
| Large language model inference | 400 |
| Distributed large-model clusters | 200 |
| Image and video generation | 150 |
| Synthetic dataset generation | 100 |
| Training experiments | 50 |
| Available reserve capacity | 100 |
| **Total** | **1,000** |

This allocation is illustrative rather than a fixed network policy.

Clusters can be created, expanded, dissolved, or reorganized according to computational demand and node availability.

## 7. The Computational Marketplace

Bitllama treats computational power as an economic resource.

Hardware owners determine the price at which they are willing to provide computational services.

Consumers determine the maximum amount they are willing to pay.

The network matches supply and demand according to price, performance, compatibility, and reliability.

Potential pricing models include:

- Price per inference request
- Price per million tokens
- Price per GPU-second
- Price per GPU-hour
- Price per completed computational task
- Price per reserved computational capacity

Competition between hardware providers may improve resource utilization and reduce computational costs.

Unlike traditional cloud infrastructure, the network does not necessarily require ownership of the underlying hardware.

## 8. Multi-Node Payment Distribution

When multiple nodes contribute to a single workload, the resulting payment can be distributed among participating hardware providers.

Consider an inference request priced at $0.01.

| Node | Computational contribution | Payment |
|---|---:|---:|
| Node A | 30% | $0.0030 |
| Node B | 25% | $0.0025 |
| Node C | 25% | $0.0025 |
| Node D | 20% | $0.0020 |
| **Total** | **100%** | **$0.0100** |

This example excludes transaction fees and potential protocol fees.

Compensation may be calculated using verified computational time, assigned model layers, hardware utilization, or agreed contractual pricing.

To make micropayments economically viable, Bitllama may utilize payment aggregation, escrow mechanisms, payment channels, or low-cost blockchain settlement infrastructure.

## 9. Network Scalability

The theoretical aggregate memory capacity of the network increases as additional hardware providers participate.

Assuming an average of 12 GB of VRAM per GPU:

| Participating GPUs | Aggregate physical VRAM |
|---:|---:|
| 10 | 120 GB |
| 100 | 1.2 TB |
| 1,000 | 12 TB |
| 10,000 | 120 TB |
| 100,000 | 1.2 PB |
| 1,000,000 | 12 PB |

These figures represent aggregate physical resources, not unified memory or guaranteed simultaneously usable capacity.

Actual computational performance depends on hardware capabilities, node availability, network conditions, scheduling efficiency, and workload characteristics.

The primary advantage of a large network is its ability to support many independent workloads and dynamically assembled clusters.

## 10. Hardware Compatibility

Bitllama aims to support heterogeneous computational infrastructure.

Potential hardware includes:

- NVIDIA GeForce and professional GPUs
- AMD Radeon and Instinct GPUs
- Intel Arc GPUs
- Apple Silicon devices
- CPU-based computational nodes
- Dedicated AI accelerators

Different hardware may require different execution backends, drivers, and computational libraries.

The network scheduler should identify compatible combinations rather than assuming that every device can participate in every workload.

This approach allows older and less powerful hardware to remain economically useful for smaller models and specialized computational tasks.

## 11. Reliability and Fault Tolerance

Unlike centralized data centers, independently operated computers may disconnect unexpectedly.

A distributed network must therefore tolerate unreliable participants.

Potential mechanisms include:

- Continuous node health monitoring
- Automatic workload reassignment
- Redundant execution
- Temporary cluster membership
- Model segment replication
- Computational checkpoints
- Node reputation systems
- Automatic recovery following disconnection

For distributed inference, redundant model stages may allow a failed participant to be replaced without reconstructing the entire cluster.

These mechanisms introduce additional computational and communication costs that must be balanced against reliability requirements.

## 12. Security and Computational Verification

A decentralized computational marketplace must address the possibility of dishonest participants.

A node may claim to have executed a workload without actually performing the required computation, misrepresent its hardware, or return manipulated results.

Potential verification mechanisms include:

- Randomized computational challenges
- Redundant execution across independent nodes
- Model and software integrity verification
- Cryptographic workload receipts
- Reputation-based scheduling
- Trusted execution environments
- Escrow-based payment settlement

Cryptographic receipts alone do not prove that a neural network was executed correctly.

Reliable and economically efficient verification of arbitrary AI computation remains an important research challenge.

## 13. Privacy

Distributed computation introduces privacy considerations.

Participating nodes may receive user prompts, model activations, generated outputs, or other sensitive information.

Encrypted network communication protects data during transmission but does not automatically protect it from the computer performing the computation.

Bitllama should therefore support different trust and privacy configurations, including trusted node groups, private clusters, and specialized confidential computing infrastructure where available.

Sensitive workloads should not be assigned to untrusted participants without appropriate safeguards.

## 14. Network Communication

Internet connectivity is a fundamental constraint of distributed GPU computing.

Unlike GPUs connected through PCI Express or specialized high-speed interconnects, independently operated computers communicate through conventional networks.

The distributed execution layer must account for:

- Network latency
- Available bandwidth
- Packet loss
- Connection stability
- Geographic distance
- Communication frequency

Bitllama should prioritize computational workloads with high computation-to-communication ratios.

Nodes participating in tightly coupled workloads may be grouped according to measured network proximity.

Geographically distributed nodes remain particularly suitable for independent inference requests and batch computational tasks.

## 15. Energy Efficiency and Infrastructure Utilization

Bitllama aims to improve the utilization of existing computational infrastructure.

Rather than requiring every AI consumer to purchase dedicated hardware, computational resources can be shared among multiple users.

Potential benefits include:

- Reduced barriers to accessing AI computation
- Extended economic usefulness of existing hardware
- Improved utilization of idle GPUs
- Additional income opportunities for hardware owners
- Reduced dependence on centralized infrastructure investment

However, distributed computing is not inherently more energy-efficient than centralized data centers.

Actual environmental benefits depend on hardware efficiency, electricity sources, network overhead, and whether distributed workloads replace or create additional computational demand.

## 16. Use Cases

The Bitllama network could support a broad range of computational services:

**Artificial intelligence inference:** Running language models, assistants, and autonomous AI agents.

**Distributed large-model execution:** Combining independently owned GPUs to execute models exceeding individual device memory capacity.

**Synthetic data generation:** Producing large-scale datasets for AI training and research.

**Image and video generation:** Distributing rendering and generative AI workloads.

**Scientific computing:** Executing independent simulations and numerical experiments.

**Model fine-tuning:** Providing computational resources for specialized AI models.

**Software development:** Supporting automated coding, testing, and AI-assisted development.

**General-purpose GPU computing:** Offering computational resources beyond language model inference.

## 17. Development Roadmap

### Phase I — Decentralized AI Inference

- Independent computational nodes
- Ollama integration
- Node discovery
- Model availability
- Request-based pricing
- Direct computational payments

### Phase II — Computational Marketplace

- Automatic node selection
- Hardware benchmarking
- Dynamic pricing
- Node reputation
- Workload queues
- Payment aggregation

### Phase III — Distributed GPU Clusters

- Multi-node execution backend
- Model partitioning
- Pipeline parallelism
- Distributed VRAM utilization
- Latency-aware cluster formation
- Multi-node payment distribution

### Phase IV — Distributed AI Infrastructure

- Synthetic dataset generation
- Image and video workloads
- Distributed fine-tuning
- Automated computational markets
- Redundant execution
- Advanced computational verification

### Phase V — Open Computational Economy

- Independent scheduling providers
- Permissionless protocol participation
- Cross-platform computational services
- Private and public computational clusters
- Research into decentralized model training
- General-purpose distributed GPU computing

## 18. Existing Research and Technical Foundations

Bitllama can build upon existing open-source research and distributed computing technologies.

Relevant projects include:

- Petals — distributed large language model inference over the internet
- llama.cpp — efficient local inference and remote computational backends
- Distributed Llama — distributed language model execution
- Exo — heterogeneous distributed AI computing
- Ollama — local AI model deployment and inference

These projects provide potential technical foundations rather than confirmed Bitllama integrations.

Bitllama's proposed contribution is the combination of distributed AI computation with an open economic marketplace for independently owned hardware.

## 19. Long-Term Vision

The internet transformed independently owned computers into a global communication network.

Peer-to-peer protocols transformed independently stored files into globally distributed information resources.

Bitllama seeks to apply a similar principle to computational power.

A graphics card should not be limited to serving its physical owner. It should be capable of participating in a global computational economy whenever its resources are available.

In this economy, individuals become infrastructure providers.

Computational resources become accessible through open protocols.

Artificial intelligence becomes less dependent on the ownership of centralized data centers.

The ultimate objective is not to construct the world's largest individual supercomputer, but to enable independently owned computers to collectively function as a global computational infrastructure.

## 20. Conclusion

Bitllama proposes an alternative model for artificial intelligence infrastructure based on distributed ownership, open participation, and economic cooperation.

By connecting independently owned GPUs, the network could expand access to computational resources, create income opportunities for hardware owners, and enable new forms of distributed artificial intelligence.

The proposed architecture combines independent inference, dynamic GPU clustering, computational scheduling, and financial settlement into a unified computational marketplace.

Significant technical challenges remain, particularly in distributed execution, computational verification, privacy, fault tolerance, and network performance.

Nevertheless, the underlying principle is straightforward:

**Computational power should be accessible to everyone, contributed by anyone, and controlled by no single entity.**

---

**Bitllama**

*The decentralized computational economy.*

https://bitllama.app

---

### References

1. Petals — https://github.com/bigscience-workshop/petals
2. llama.cpp — https://github.com/ggml-org/llama.cpp
3. Distributed Llama — https://github.com/b4rtaz/distributed-llama
4. Exo — https://github.com/exo-explore/exo
5. Ollama — https://github.com/ollama/ollama
6. Bitllama — https://github.com/danielng01/Iris-OS-Builds/tree/master/apps/bitllama

### Document Status

This whitepaper describes a proposed technical architecture and long-term development vision. Distributed GPU clustering, computational verification, decentralized scheduling, and distributed training are proposed capabilities and should not be interpreted as fully implemented or experimentally validated features of the current Bitllama software.