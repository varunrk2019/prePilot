import pytest

from app.knowledge.library import ALL_CARDS, TOPICS, canonicalise, notes_for, rank_cards

# (spoken question, card id that must appear in the top 2)
CASES = [
    ("What's the difference between LangChain and LangGraph?", "langchain-vs-langgraph"),
    ("what is the difference between lang chain and lang graph", "langchain-vs-langgraph"),
    ("how does lang graph checkpointing work", "langgraph"),
    ("can you explain what langgraph is", "langgraph"),
    ("what is langchain used for", "langchain"),
    ("what is RAG", "rag"),
    ("how would you build a rag pipeline", "rag"),
    ("how do you chunk documents for retrieval", "rag"),
    ("how do AI agents work", "ai-agents"),
    ("what is the react pattern in agents", "ai-agents"),
    ("what is a multi agent system", "multi-agent"),
    ("how does tool calling work", "tool-calling"),
    ("what is MCP", "tool-calling"),
    ("what is m c p in the context of llms", "tool-calling"),
    ("explain l l m", "llm-basics"),
    ("how does a large language model generate text", "llm-basics"),
    ("explain self attention in transformers", "transformer-attention"),
    ("how do you evaluate an llm application", "llm-evals"),
    ("what is prompt injection", "llm-safety-guardrails"),
    ("how do you reduce hallucinations", "hallucination"),
    ("fine tuning versus rag", "rag-vs-finetuning"),
    ("how does a vector database find similar items", "embeddings-vector-search"),
    ("how do you reduce llm latency and cost", "llm-latency-cost"),
    ("how do you give an agent memory", "agent-memory"),
    ("how does a hash map work internally in java", "java-collections"),
    ("how does concurrent hashmap work", "java-collections"),
    ("how does garbage collection work in java", "java-memory-gc"),
    ("what is a deadlock in java", "java-concurrency"),
    ("difference between synchronized and volatile", "java-concurrency"),
    ("how do virtual threads work", "java-concurrency"),
    ("what are java streams", "java-streams"),
    ("why does transactional not work when calling a method in the same class in spring", "spring-core"),
    ("is a string immutable in java and why", "java-oop-core"),
    ("explain database indexing", "db-indexes"),
    ("what is a composite index", "db-indexes"),
    ("explain acid and isolation levels", "db-transactions"),
    ("what are the transaction isolation levels", "db-transactions"),
    ("difference between inner join and left join", "db-sql-basics"),
    ("what is the difference between sql and no sequel", "sql-vs-nosql"),
    ("explain the CAP theorem", "sql-vs-nosql"),
    ("what is the N plus one problem", "db-performance"),
    ("how do you paginate efficiently", "db-performance"),
    ("what is keyset pagination", "db-performance"),
    ("what is cache aside", "caching-strategies"),
    ("how do you handle a cache stampede", "caching-strategies"),
    ("when do you use sliding window", "algo-approach"),
    ("what is the time complexity of quicksort", "algo-sorting-complexity"),
    ("how does dijkstra work", "algo-graphs-dp"),
    ("how do you implement an lru cache", "algo-data-structures"),
    ("how do you approach a dynamic programming problem", "algo-graphs-dp"),
    ("how do you approach a system design interview", "hld-framework"),
    ("what is a load balancer and consistent hashing", "hld-scaling-building-blocks"),
    ("what is a kafka consumer group", "hld-messaging-kafka"),
    ("how do you guarantee ordering in kafka", "hld-messaging-kafka"),
    ("what is idempotency and the outbox pattern", "hld-reliability-patterns"),
    ("monolith versus microservices", "hld-microservices"),
    ("rest versus grpc", "hld-api-design"),
    ("how do you design a url shortener", "hld-url-shortener"),
    ("design a rate limiter", "hld-rate-limiter"),
    ("how would you design a news feed", "hld-news-feed-chat"),
    ("explain the solid principles", "lld-solid"),
    ("what design patterns have you used", "lld-design-patterns"),
    ("how do you make a singleton thread safe", "lld-design-patterns"),
    ("how would you approach a low level design problem like a parking lot", "lld-approach"),
    ("what is the producer consumer problem", "lld-concurrency-design"),
]

# Non-technical questions (statements never reach the library: the detector filters them first).
NO_MATCH = ["tell me about your weakness", "why do you want to work here",
            "where do you see yourself in five years", "what motivates you",
            "do you have any questions for us", "tell me about a time you led a team",
            "why are you leaving your current job", "what are your salary expectations"]


def test_library_is_well_formed():
    ids = [c.id for c in ALL_CARDS]
    assert len(ids) == len(set(ids)) >= 45
    for c in ALL_CARDS:
        assert c.topic in TOPICS, c.id
        assert len(c.body.split()) >= 40 and len(c.keywords.split()) >= 4, c.id
    assert {c.topic for c in ALL_CARDS} == TOPICS  # every requested area is covered


@pytest.mark.parametrize("question,expected", CASES)
def test_the_right_card_is_found(question, expected):
    got = [c.id for c, _ in rank_cards(question, k=2)]
    assert expected in got, f"{question!r} -> {got}"


@pytest.mark.parametrize("question", NO_MATCH)
def test_non_technical_questions_pull_no_notes(question):
    assert notes_for(question) == []


def test_asr_spellings_are_canonicalised():
    assert "langchain" in canonicalise("lang chain") and "langgraph" in canonicalise("Lang Graph")
    assert "llm" in canonicalise("l l m") and "nosql" in canonicalise("no sequel")
    assert "n+1" in canonicalise("n plus one")


def test_type_hint_prefers_matching_topic():
    plain = rank_cards("when do you use sliding window", k=1)[0][0].topic
    boosted = rank_cards("when do you use sliding window", k=1, qtype="coding")[0][0].topic
    assert boosted == "algorithms"
    assert plain in {"algorithms", "system_design"}


def test_retrieval_is_fast_and_never_raises():
    import time
    t0 = time.perf_counter()
    for q in ["", "???", "a" * 5000, "😀 " * 300, "kafka " * 400]:
        rank_cards(q)
    assert time.perf_counter() - t0 < 2.0
