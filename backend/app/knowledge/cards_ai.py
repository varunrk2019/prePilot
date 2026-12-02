"""Reference cards: AI / LLM / agents. Accurate background for the model to paraphrase, not recite.

Keep these conceptual: framework APIs change fast, so version-specific details are left out.
"""
from __future__ import annotations

from app.knowledge.card import Card

AI_CARDS: list[Card] = [
    Card(
        "llm-basics", "ai", "How LLMs work",
        "llm large language model transformer token tokens context window pretraining next token "
        "predict temperature top p sampling fine tuning rlhf alignment gpt claude",
        """- An LLM is a transformer trained to predict the next token; at inference it generates one token at a time, feeding its own output back in.
- Training: large-scale pretraining on text, then supervised fine-tuning on instructions, then preference tuning (RLHF or similar) to make it helpful and safe.
- Context window = how many tokens it can see at once (prompt + output). Cost and latency grow with tokens.
- Sampling: temperature and top-p control randomness. Low for extraction and code, higher for creative text.
- Limits: can hallucinate, has a knowledge cutoff, and does not truly 'look things up' unless given tools or retrieved context.""",
    ),
    Card(
        "transformer-attention", "ai", "Transformers and attention",
        "transformer attention self attention query key value multi head positional encoding kv cache "
        "quadratic context",
        """- Self-attention lets every token weigh every other token: each token makes a query, key and value; attention scores come from query-key similarity, then mix the values.
- Multi-head attention runs several attention patterns in parallel so the model can track different relationships.
- Positional information is added because attention alone ignores order.
- Cost: attention is roughly quadratic in sequence length, which is why long contexts are expensive.
- At inference a KV cache stores past keys and values so each new token does not recompute the whole prefix.""",
    ),
    Card(
        "prompting", "ai", "Prompting techniques",
        "prompt prompting engineering system prompt few shot zero shot chain of thought cot structured "
        "output json schema delimiters",
        """- Be explicit: role, task, constraints, output format. Put instructions in the system prompt and data in clearly delimited sections.
- Few-shot examples steer format and tone better than long descriptions.
- Chain-of-thought (asking for step-by-step reasoning) helps on multi-step problems; reasoning-tuned models do this internally.
- For machine-readable output use structured output or a JSON schema, and validate it; never trust free text.
- Treat prompts like code: version them and test them against a fixed set of cases.""",
    ),
    Card(
        "rag", "ai", "Retrieval-augmented generation (RAG)",
        "rag retrieval augmented generation chunking chunk embedding vector database retriever rerank "
        "reranker hybrid search grounding knowledge base top k",
        """- Pipeline: ingest documents, split into chunks, embed them, store in a vector index; at query time embed the question, retrieve top-k chunks, put them in the prompt, generate an answer grounded in them.
- Why RAG: fresh or private knowledge without retraining, citations, and less hallucination.
- Chunking is the big lever: too small loses context, too big dilutes relevance. Overlap and structure-aware splitting (headings) help.
- Quality upgrades: hybrid search (keyword BM25 + dense vectors), a reranker on the top results, query rewriting, metadata filters.
- Typical failures: the right chunk is never retrieved, the model ignores the context, or stale data. Measure retrieval and generation separately.""",
    ),
    Card(
        "embeddings-vector-search", "ai", "Embeddings and vector search",
        "embedding embeddings vector similarity cosine ann hnsw ivf faiss pgvector pinecone vector "
        "database dimension semantic search",
        """- An embedding maps text to a vector so that similar meaning is close in space; compare with cosine similarity or dot product.
- Exact nearest-neighbour search is slow at scale, so vector databases use approximate indexes such as HNSW (graph based) or IVF (clustered), trading a little recall for speed.
- Options: pgvector if you already run Postgres, FAISS as a library, managed stores for scale.
- Use the same embedding model for documents and queries; re-embed everything if you change the model.
- Pure semantic search can miss exact terms like IDs and names, which is why hybrid search is common.""",
    ),
    Card(
        "rag-vs-finetuning", "ai", "RAG vs fine-tuning vs prompting",
        "fine tuning finetuning lora peft qlora rag versus prompting when to fine tune distillation",
        """- Prompting first: cheapest, fastest to iterate.
- RAG when the problem is knowledge: private, changing or large data, plus the need for sources.
- Fine-tuning when the problem is behaviour: consistent style, format, domain jargon, or shrinking cost by distilling a big model into a small one.
- Fine-tuning does not reliably add new facts; RAG does that better. They combine well.
- LoRA / PEFT trains small adapter weights instead of the whole model, which makes fine-tuning much cheaper.""",
    ),
    Card(
        "ai-agents", "ai", "AI agents",
        "agent agents agentic ai agent loop react planning tools tool use autonomous workflow reasoning "
        "act observe",
        """- An agent is an LLM in a loop: it decides the next action, calls a tool, observes the result, and repeats until the goal is done or it stops.
- ReAct is the classic pattern: reason, act, observe, reason again.
- Core pieces: the model, tools, memory or state, a planner or prompt policy, and stop conditions.
- Workflow vs agent: if the steps are known, use a fixed workflow (more predictable, cheaper). Use an agent only when the path genuinely depends on intermediate results.
- Risks to design for: infinite loops, runaway cost, wrong tool use, prompt injection through tool outputs. Add step limits, budgets, validation and human approval for risky actions.""",
    ),
    Card(
        "tool-calling", "ai", "Tool / function calling",
        "tool calling function calling tools schema json arguments structured output parallel tool "
        "calls mcp model context protocol",
        """- You describe tools with a name, description and JSON schema; the model replies with a structured call instead of text; your code validates and executes it, then returns the result to the model.
- The model never runs anything itself; your application is the executor, so validation and permissions live in your code.
- Good tool design: few, well-named tools, tight schemas, clear error messages the model can recover from.
- MCP (Model Context Protocol) is an open standard for exposing tools, resources and prompts to AI applications through servers, so one integration works across clients.
- Least privilege: give the agent only the scopes it needs.""",
    ),
    Card(
        "langchain", "ai", "LangChain",
        "langchain lang chain lcel runnable chain prompt template output parser retriever tools "
        "integrations framework",
        """- LangChain is a framework of building blocks for LLM apps: model wrappers, prompt templates, output parsers, retrievers, tools, and integrations with many vector stores and providers.
- Chains compose steps; LCEL (the expression language) pipes runnables together with the | operator and gives streaming, batching and async for free.
- Value: fast prototyping and a large integration catalogue. Cost: extra abstraction, so debugging can be harder; some teams call provider SDKs directly for simple cases.
- For agents and anything with loops or state, current guidance is to use LangGraph; recent LangChain agent helpers are built on top of it. Check the docs for the version you use.""",
    ),
    Card(
        "langgraph", "ai", "LangGraph",
        "langgraph lang graph stateful graph nodes edges conditional edges state checkpoint "
        "checkpointer human in the loop interrupt persistence durable execution cycles",
        """- LangGraph models an agent or workflow as a graph: nodes are functions (LLM calls, tools, plain code), edges decide what runs next, and conditional edges route based on state.
- A shared, typed state flows through the graph; reducers define how updates merge (for example appending messages).
- Unlike simple linear chains, graphs can have cycles, which is what an agent loop needs.
- Checkpointing saves state after each step, which gives memory across turns, resume after failure, and time-travel debugging.
- Human-in-the-loop: you can interrupt before a sensitive node, let a person approve or edit state, then continue.
- Also supports streaming and sub-graphs for multi-agent setups.""",
    ),
    Card(
        "langchain-vs-langgraph", "ai", "LangChain vs LangGraph",
        "langchain versus langgraph difference lang chain lang graph when to use which agent orchestration",
        """- LangChain: components and simple chains, mostly straight-line pipelines (prompt, model, parser, retriever).
- LangGraph: orchestration. Explicit state, branching, loops, persistence and human approval. It is the right tool when control flow matters.
- They are complementary: LangGraph nodes often use LangChain components (models, tools, retrievers).
- Rule of thumb: one-shot or linear flow, use plain code or a chain; agents with loops, retries, long-running or approval steps, use LangGraph.
- Alternatives exist (plain SDK code, other agent frameworks), so say what you would pick and why.""",
    ),
    Card(
        "multi-agent", "ai", "Multi-agent systems",
        "multi agent multiagent supervisor router handoff orchestrator worker hierarchical crew "
        "collaboration swarm",
        """- Patterns: a supervisor that routes to specialist agents, hierarchical teams, peer handoffs, or a pipeline of roles (planner, researcher, writer, reviewer).
- Why: smaller prompts per agent, specialised tools, parallel work, separation of concerns.
- Costs: more tokens, more latency, harder debugging, and compounding errors between agents.
- Start with one agent plus tools; split only when a single prompt or toolset becomes unmanageable or you need parallelism.
- Keep shared state explicit and cap the number of hand-offs.""",
    ),
    Card(
        "agent-memory", "ai", "Memory for agents",
        "memory short term long term conversation history summarisation episodic semantic vector store "
        "state context management",
        """- Short-term memory: the conversation or task state inside the context window; trim or summarise when it grows.
- Long-term memory: facts and preferences stored outside the model (database or vector store) and retrieved when relevant.
- Useful split: episodic (what happened), semantic (facts), procedural (how to do things, often in prompts).
- Pitfalls: stale or wrong memories, privacy, and context bloat. Add expiry, user control and relevance filtering.""",
    ),
    Card(
        "llm-evals", "ai", "Evaluating LLM apps",
        "evaluation evals eval llm as judge golden set ragas faithfulness answer relevance context "
        "precision recall regression testing metrics",
        """- Build a golden set of real questions with expected answers or criteria; run it on every prompt or model change like a regression suite.
- RAG metrics: retrieval (recall@k, context precision) and generation (faithfulness to the context, answer relevance).
- LLM-as-judge scales review but has biases (prefers longer answers, its own style), so calibrate against human labels.
- For agents also measure task success, tool-call correctness, steps and cost.
- Online: log traces, sample for review, track user feedback, and watch for drift.""",
    ),
    Card(
        "llm-safety-guardrails", "ai", "Guardrails and prompt injection",
        "guardrails safety prompt injection indirect jailbreak pii redaction moderation validation "
        "least privilege security",
        """- Prompt injection: untrusted text (user input, web pages, documents, tool output) contains instructions the model may follow. Indirect injection arrives through retrieved or tool content.
- Defences are layered: separate and label untrusted data, validate and constrain outputs, least-privilege tools, no secrets in prompts, human approval for destructive actions, and monitoring.
- No prompt alone makes a system injection-proof, so assume the model can be tricked and limit the blast radius.
- Also: PII redaction, output moderation, rate and cost limits, and audit logs.""",
    ),
    Card(
        "llm-latency-cost", "ai", "Latency and cost of LLM apps",
        "latency cost optimisation streaming prompt caching semantic cache batching quantization "
        "model routing token budget throughput speculative decoding",
        """- Stream tokens so users see output immediately; time-to-first-token matters more than total time.
- Cut tokens: shorter prompts, retrieve less but better, cap output length.
- Prompt caching reuses a repeated prefix; a semantic cache reuses answers to near-identical questions.
- Route by difficulty: a small fast model for easy requests and a larger one for hard ones.
- Serving side: batching, quantisation, KV-cache reuse, speculative decoding.
- Measure p50 and p95 latency and cost per request, not just averages.""",
    ),
    Card(
        "hallucination", "ai", "Reducing hallucinations",
        "hallucination hallucinate grounding citations factuality mitigation confidence verification",
        """- Ground answers in retrieved or provided context and tell the model to say when the context does not contain the answer.
- Ask for citations and verify them; add a second-pass check for key claims.
- Lower temperature for factual tasks; constrain output with schemas or tools (calculator, database) for exact data.
- Evaluate on questions where the right behaviour is to abstain.
- You can reduce hallucinations a lot but not eliminate them, so keep a human in the loop for high-stakes use.""",
    ),
    Card(
        "context-engineering", "ai", "Context windows and long context",
        "context window long context lost in the middle summarisation compression context engineering "
        "stuffing vs retrieval",
        """- Models use information best at the start and end of the context; material buried in the middle can be missed.
- Prefer retrieving the few relevant passages over stuffing everything in.
- Manage history with rolling summaries, and drop or compress tool output you no longer need.
- Order matters: stable instructions first (cache friendly), then data, then the question.
- Bigger windows do not remove the need to curate what goes in; cost and noise still grow.""",
    ),
]
