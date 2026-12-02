"""Reference cards: algorithms, system design (HLD) and low-level design (LLD)."""
from __future__ import annotations

from app.knowledge.card import Card

ALGO_CARDS: list[Card] = [
    Card(
        "algo-approach", "algorithms", "How to approach a coding problem",
        "coding problem approach algorithm brute force optimise edge cases complexity two pointers "
        "sliding window binary search bfs dfs dynamic programming heap hash map prefix sum",
        """- Talk first: restate the problem, ask about input size and edge cases, give a brute-force idea and its complexity.
- Then optimise by recognising a pattern: hash map for lookups, two pointers or sliding window for arrays and strings, binary search on sorted or monotonic data, BFS/DFS for graphs and trees, heap for top-k, DP when subproblems overlap, prefix sums for range queries.
- State the final time and space complexity, then code cleanly, then test with a small example and an edge case.
- Name trade-offs out loud (time vs memory).""",
    ),
    Card(
        "algo-sorting-complexity", "algorithms", "Sorting and complexity",
        "sorting quicksort mergesort heapsort counting sort big o time complexity space complexity "
        "stable sort binary search",
        """- Quicksort: O(n log n) average, O(n^2) worst case (bad pivots), in place, not stable. Merge sort: O(n log n) always, stable, needs O(n) extra space. Heap sort: O(n log n), in place, not stable.
- Comparison sorts cannot beat O(n log n); counting and radix sorts can for bounded keys.
- Binary search is O(log n) on sorted data; halve the range each step.
- Language sorts are usually hybrids (Timsort in Python and Java object sorting, introsort in C++).""",
    ),
    Card(
        "algo-data-structures", "algorithms", "Data structure trade-offs",
        "data structure array linked list hash table heap priority queue trie stack queue lru cache "
        "doubly linked list tree bst balanced",
        """- Array: O(1) index, costly middle inserts. Linked list: O(1) insert given the node, O(n) search.
- Hash table: O(1) average lookup, no ordering. Balanced BST: O(log n) with sorted order. Heap: O(1) peek, O(log n) push and pop, used for top-k and scheduling.
- Trie: prefix lookups such as autocomplete. Stack for LIFO and parentheses; queue for BFS.
- LRU cache: a hash map plus a doubly linked list gives O(1) get and put.""",
    ),
    Card(
        "algo-graphs-dp", "algorithms", "Graphs and dynamic programming",
        "graph dijkstra shortest path topological sort union find bfs dfs cycle dynamic programming "
        "memoization knapsack subproblem",
        """- BFS finds shortest paths in unweighted graphs; Dijkstra handles non-negative weights in O((V+E) log V) with a heap; Bellman-Ford handles negative edges.
- Topological sort orders a DAG (dependencies); union-find tracks connected components in near-constant time.
- Dynamic programming: define the state, the recurrence and the base case; use memoisation (top-down) or a table (bottom-up); then see if you can compress space.
- Recognise DP when brute force repeats the same subproblems and the problem asks for a count, min or max.""",
    ),
]

HLD_CARDS: list[Card] = [
    Card(
        "hld-framework", "system_design", "System design interview framework",
        "system design high level design hld framework requirements estimation api data model "
        "components bottlenecks trade offs scalability walkthrough",
        """- Clarify functional requirements and the non-functional ones (scale, latency, availability, consistency).
- Do rough capacity maths: users, requests per second, storage per day, read/write ratio.
- Sketch the API and the core data model, then the high-level boxes: clients, load balancer, services, database, cache, queue.
- Deep-dive the one or two hardest parts (hot keys, fan-out, consistency), then call out bottlenecks and trade-offs.
- Talk through failure modes and how you would monitor the system.""",
    ),
    Card(
        "hld-scaling-building-blocks", "system_design", "Scaling building blocks",
        "scale scaling load balancer l4 l7 horizontal vertical stateless cdn cache replication "
        "sharding consistent hashing message queue async rate limiting availability",
        """- Make services stateless so you can add instances behind a load balancer (L4 for TCP speed, L7 for routing on HTTP).
- CDN for static and cacheable content; caches in front of the database for hot reads.
- Database: read replicas for read scale, sharding for write scale; consistent hashing spreads keys and limits data movement when nodes change.
- Queues decouple producers and consumers, absorb spikes and enable async work.
- Availability: replicate across zones, health checks, timeouts, retries with backoff, circuit breakers.""",
    ),
    Card(
        "hld-messaging-kafka", "system_design", "Messaging and Kafka",
        "kafka message queue rabbitmq sqs partition consumer group offset ordering at least once "
        "exactly once idempotent consumer pub sub event driven",
        """- Kafka is a distributed, partitioned, replicated log. Producers append to topic partitions; consumer groups read them in parallel, one consumer per partition within a group.
- Ordering is guaranteed only within a partition, so pick the partition key (for example user or order id) deliberately.
- Delivery is usually at-least-once, so consumers must be idempotent; exactly-once needs transactions or idempotent producers plus careful sinks.
- Retention lets you replay events. Use a dead-letter topic for poison messages.
- RabbitMQ and SQS are classic work queues (per-message ack and routing); Kafka shines for high-throughput streams and replay.""",
    ),
    Card(
        "hld-reliability-patterns", "system_design", "Reliability and consistency patterns",
        "idempotency idempotent retry backoff circuit breaker saga outbox pattern distributed "
        "transaction eventual consistency two phase commit",
        """- Idempotency keys make retries safe: the same request twice has the effect of once.
- Retries need exponential backoff with jitter and a cap; circuit breakers stop hammering a failing dependency.
- Across services, avoid two-phase commit; use sagas (a sequence of local transactions with compensating actions).
- Outbox pattern: write the event to an outbox table in the same transaction as the data change, then publish it, so you never lose or invent events.
- Accept eventual consistency where the product allows it, and strong consistency only where it matters (payments, inventory).""",
    ),
    Card(
        "hld-api-design", "system_design", "API design",
        "api design rest grpc graphql http methods idempotent pagination versioning authentication "
        "jwt oauth rate limit status codes",
        """- REST: resources as nouns, HTTP verbs for actions; GET, PUT and DELETE are idempotent, POST is not by default.
- Paginate lists (cursor-based scales better than offset), version the API, and return clear status codes and error bodies.
- Auth: sessions or JWTs for identity, OAuth 2.0 for delegated access; always TLS; rate limit per client.
- gRPC suits internal low-latency service calls with typed contracts; GraphQL lets clients choose fields but needs query cost controls.""",
    ),
    Card(
        "hld-microservices", "system_design", "Microservices vs monolith",
        "microservices monolith service boundaries modular monolith distributed system deployment "
        "independent scaling",
        """- A monolith is simpler to build, test and deploy; microservices buy independent deployment and scaling at the cost of network failures, distributed data and operational overhead.
- Start modular, split along clear business boundaries when team or scaling pressure justifies it.
- Each service owns its data; avoid shared databases. Invest in observability (tracing, logs, metrics) early.""",
    ),
    Card(
        "hld-url-shortener", "system_design", "Design: URL shortener",
        "url shortener tiny url bitly short link design hash base62 redirect",
        """- Requirements: create short link, redirect fast, high read-to-write ratio, optional expiry and analytics.
- Generate a unique short code: a counter or ID generator encoded in base62 (no collisions), or a hash with collision checks. Counters need a distributed ID service.
- Store code to long URL in a key-value or relational table; cache hot codes; redirect with HTTP 301 or 302 (302 if you need analytics on every hit).
- Scale reads with caching and replicas; shard by code; handle abuse with rate limits.""",
    ),
    Card(
        "hld-rate-limiter", "system_design", "Design: rate limiter",
        "rate limiter rate limiting token bucket leaky bucket sliding window fixed window redis "
        "distributed throttling",
        """- Algorithms: fixed window (simple, bursty at edges), sliding window (smoother, more memory), token bucket (allows bursts up to a cap, refills steadily), leaky bucket (smooth output).
- Distributed version: keep counters in Redis with atomic operations (INCR with expiry, or a Lua script) keyed by user, API key or IP.
- Return 429 with Retry-After; decide fail-open or fail-closed if the limiter store is down.
- Place it at the gateway or load balancer; configure limits per client tier.""",
    ),
    Card(
        "hld-news-feed-chat", "system_design", "Design: news feed and chat",
        "news feed timeline twitter instagram fan out chat messaging whatsapp websocket notification "
        "design",
        """- Feed: fan-out on write (precompute each follower's feed, fast reads, expensive for celebrities) vs fan-out on read (compute at read time, cheap writes, slow reads). Real systems mix them: push for normal users, pull for celebrities.
- Store posts in a scalable store, feeds in a cache or sorted sets, media in object storage behind a CDN.
- Chat: persistent connections (WebSocket), a gateway that tracks which server holds each user, message queue for delivery, per-conversation ordering, delivery and read receipts, offline storage and push notifications.""",
    ),
]

LLD_CARDS: list[Card] = [
    Card(
        "lld-approach", "lld", "Low-level design approach",
        "low level design lld object oriented design class diagram entities relationships "
        "extensibility parking lot elevator vending machine tic tac toe library atm",
        """- Clarify requirements and scope first, including what is out of scope.
- Identify the core entities (nouns) and actions (verbs); decide relationships (has-a, is-a) and who owns what.
- Define interfaces and responsibilities, then apply patterns only where they pay off (strategy for swappable rules, factory for creation, observer for notifications, state for lifecycles).
- Think about concurrency, validation, error handling and how you would extend it, then walk one scenario end to end.
- Typical problems: parking lot, elevator, vending machine, LRU cache, rate limiter, library management.""",
    ),
    Card(
        "lld-solid", "lld", "SOLID principles",
        "solid principles single responsibility open closed liskov interface segregation dependency "
        "inversion object oriented clean code",
        """- Single responsibility: a class has one reason to change.
- Open/closed: extend behaviour by adding code, not editing tested code (strategy, polymorphism).
- Liskov substitution: subclasses must be usable wherever the base type is expected without surprises.
- Interface segregation: many small interfaces beat one fat one.
- Dependency inversion: depend on abstractions, and inject implementations; this is what makes testing easy.""",
    ),
    Card(
        "lld-design-patterns", "lld", "Design patterns",
        "design patterns singleton factory builder strategy observer decorator adapter command state "
        "template method gang of four pattern",
        """- Creational: Singleton (one instance; make it thread-safe, and note it hurts testability), Factory (hide which concrete class is created), Builder (many optional parameters).
- Structural: Adapter (make one interface fit another), Decorator (add behaviour by wrapping), Facade (simple front for a complex subsystem).
- Behavioural: Strategy (swap algorithms), Observer (publish changes to subscribers), Command (wrap a request as an object), State (behaviour changes with state), Template method.
- Say when you would use it and what it costs: patterns add indirection, so use them for a real need.""",
    ),
    Card(
        "lld-concurrency-design", "lld", "Concurrency in object design",
        "thread safe thread safety producer consumer blocking queue lock concurrent design singleton "
        "double checked locking immutable object",
        """- Prefer immutable objects and confined state; then guard shared state with the narrowest lock that works.
- Producer-consumer: a bounded blocking queue decouples the two sides and gives back-pressure.
- Thread-safe singleton: eager initialisation, a holder class, or an enum; double-checked locking needs volatile.
- When designing a cache or counter, decide what must be atomic and use concurrent collections or atomics before reaching for big locks.""",
    ),
]
