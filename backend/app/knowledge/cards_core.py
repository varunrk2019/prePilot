"""Reference cards: Java and databases."""
from __future__ import annotations

from app.knowledge.card import Card

JAVA_CARDS: list[Card] = [
    Card(
        "java-memory-gc", "java", "JVM memory and garbage collection",
        "java jvm heap stack metaspace garbage collection gc g1 zgc young generation old generation "
        "stop the world memory leak out of memory",
        """- Heap holds objects (young generation for new objects, old generation for long-lived ones); each thread has its own stack for frames and locals; class metadata lives in metaspace.
- GC finds unreachable objects and reclaims them. Young collections are frequent and cheap; old or full collections are rarer and costlier.
- G1 is the default collector since Java 9: region based, aims at predictable pause times. ZGC and Shenandoah target very low pauses on big heaps.
- Stop-the-world pauses are the thing to watch: tune heap size and collector from GC logs, not guesses.
- Leaks in Java are objects still referenced by mistake: static collections, unremoved listeners, caches without eviction, ThreadLocals.""",
    ),
    Card(
        "java-collections", "java", "Java collections internals",
        "java hashmap hash map concurrenthashmap arraylist linkedlist treemap hashset equals hashcode "
        "collision load factor resize treeify collections",
        """- HashMap: an array of buckets; the key's hashCode picks the bucket; collisions chain in a list, which becomes a red-black tree when a bucket gets long (8 entries, with table size at least 64). Resizes at load factor 0.75.
- The equals/hashCode contract: equal objects must have equal hash codes. Break it and lookups fail. Keys should be immutable.
- ConcurrentHashMap (Java 8+): lock-free reads, CAS to insert into empty bins, and synchronisation only on the head of a bin for collisions, so it scales better than a fully synchronised map.
- ArrayList is a resizable array (fast random access, slow middle inserts); LinkedList is rarely the better choice in practice because of poor cache locality.
- TreeMap is a red-black tree with sorted keys and O(log n) operations; HashSet is backed by a HashMap.""",
    ),
    Card(
        "java-concurrency", "java", "Java concurrency",
        "java concurrency thread threads synchronized volatile reentrantlock executorservice "
        "completablefuture atomic cas deadlock happens before virtual threads race condition",
        """- Race conditions come from unsynchronised access to shared mutable state. Prefer immutability and confinement; then locks or atomics.
- synchronized gives mutual exclusion and visibility; ReentrantLock adds tryLock, timeouts and fairness.
- volatile guarantees visibility and ordering of a variable but not atomicity of compound actions like count++.
- Atomic classes use compare-and-swap for lock-free updates on single variables.
- Use ExecutorService thread pools instead of raw threads; CompletableFuture composes async work.
- Deadlock needs four conditions: mutual exclusion, hold and wait, no preemption, circular wait. Break one, for example by always acquiring locks in a fixed order.
- Java 21 virtual threads make blocking-style code scale to very many concurrent tasks.""",
    ),
    Card(
        "java-oop-core", "java", "Core Java language points",
        "java string pool immutable immutability checked unchecked exception try with resources "
        "interface abstract class overloading overriding generics type erasure equals ==",
        """- String is immutable and pooled; == compares references, equals compares content. Immutability makes it safe as a map key and across threads.
- Checked exceptions must be declared or handled; unchecked (RuntimeException) are programming errors. try-with-resources closes AutoCloseable resources reliably.
- Interface vs abstract class: interfaces define a contract (with default methods); abstract classes share state and partial implementation. A class can implement many interfaces but extend one class.
- Overloading is resolved at compile time by parameter types; overriding is runtime polymorphism.
- Generics are erased at runtime (type erasure), so you cannot create a generic array or check instanceof List<String>.""",
    ),
    Card(
        "java-streams", "java", "Streams, lambdas and Optional",
        "java streams stream api lambda functional interface optional map filter reduce collect "
        "parallel stream lazy",
        """- Streams are lazy pipelines: intermediate ops (map, filter) build the pipeline and nothing runs until a terminal op (collect, reduce, forEach).
- Lambdas implement functional interfaces (one abstract method), such as Function, Predicate, Supplier.
- Keep stream operations side-effect free; parallel streams only help for large, CPU-bound, independent work and can hurt otherwise.
- Optional models 'maybe a value' in return types; do not use it for fields or parameters.""",
    ),
    Card(
        "spring-core", "java", "Spring and Spring Boot",
        "spring spring boot dependency injection ioc bean scope transactional autoconfiguration "
        "proxy aop rest controller jpa hibernate",
        """- Spring is an IoC container: it creates beans and injects dependencies, so classes depend on interfaces and are easy to test. Constructor injection is preferred.
- Spring Boot adds auto-configuration, starters and an embedded server so apps run with little setup.
- @Transactional works through proxies: calling a transactional method from another method in the same class bypasses the proxy, so no transaction starts. A classic gotcha.
- Bean scopes: singleton by default, plus prototype and request/session.
- JPA/Hibernate maps objects to tables; watch for the N+1 query problem and lazy-loading outside a transaction.""",
    ),
]

DB_CARDS: list[Card] = [
    Card(
        "db-indexes", "database", "Database indexes",
        "database index indexes b tree btree composite index covering index selectivity query "
        "performance sql explain full table scan",
        """- An index (usually a B-tree) lets the database find rows without scanning the table, turning O(n) lookups into O(log n).
- Cost: extra storage and slower writes, because every insert or update also maintains the index.
- Composite index (a, b): usable for queries on a, or a and b, but not b alone (leftmost-prefix rule). Put equality columns first, range column last.
- Covering index contains every column a query needs, so the table is never touched.
- Indexes are skipped when you wrap the column in a function, use a leading wildcard LIKE '%x', or the column has low selectivity.
- Check with EXPLAIN rather than guessing.""",
    ),
    Card(
        "db-transactions", "database", "Transactions, ACID and isolation",
        "database transaction transactions acid atomicity consistency isolation durability isolation "
        "level dirty read phantom read repeatable read serializable mvcc lock deadlock",
        """- ACID: atomic (all or nothing), consistent (constraints hold), isolated (concurrent transactions do not see each other's partial work), durable (committed data survives a crash).
- Isolation levels trade safety for concurrency: read committed (no dirty reads), repeatable read (stable rows within the transaction), serializable (as if run one at a time).
- Anomalies: dirty read, non-repeatable read, phantom read, and lost updates.
- Most databases use MVCC, keeping row versions so readers do not block writers. Postgres defaults to read committed; MySQL InnoDB defaults to repeatable read.
- Use optimistic locking (version column) for low contention and SELECT ... FOR UPDATE when conflicts are likely. Keep transactions short to reduce deadlocks.""",
    ),
    Card(
        "db-sql-basics", "database", "SQL, joins and normalisation",
        "sql join inner join left join outer join group by having window function normalization "
        "normalisation denormalization first normal form foreign key primary key",
        """- INNER JOIN keeps matching rows; LEFT JOIN keeps all rows from the left table plus matches (nulls otherwise).
- WHERE filters rows before grouping; HAVING filters groups after aggregation.
- Window functions (ROW_NUMBER, RANK, SUM OVER) compute across related rows without collapsing them, handy for top-N per group and running totals.
- Normalisation removes duplication (1NF atomic values, 2NF no partial dependency, 3NF no transitive dependency), which keeps data consistent. Denormalise deliberately for read performance.
- Primary key identifies a row; foreign keys enforce relationships.""",
    ),
    Card(
        "sql-vs-nosql", "database", "SQL vs NoSQL and CAP",
        "sql nosql mongodb cassandra dynamodb redis cap theorem eventual consistency sharding "
        "replication partitioning relational document key value",
        """- Relational (Postgres, MySQL): strong schema, joins, transactions; scale vertically first, then read replicas, then sharding.
- NoSQL families: document (MongoDB), key-value (Redis, DynamoDB), wide-column (Cassandra), graph. They trade joins and strict consistency for flexible schema and horizontal scale.
- CAP: during a network partition you must choose consistency or availability. It is a statement about behaviour under partitions, not a menu to pick two of three all the time.
- Replication copies data for availability and read scale; sharding splits data across nodes for write and storage scale.
- Choose by access patterns: relational for complex queries and integrity; NoSQL for simple access at huge scale.""",
    ),
    Card(
        "db-performance", "database", "Query performance and scaling reads",
        "query optimization optimisation slow query n+1 pagination keyset offset connection pool "
        "read replica caching explain analyze",
        """- Start with EXPLAIN ANALYZE to see scans, joins and row estimates; fix the worst query first.
- N+1 problem: one query for a list, then one per item. Fix with joins or batched fetches.
- Pagination: OFFSET gets slower as the offset grows; keyset (seek) pagination using the last seen key stays fast.
- Use connection pooling; databases handle a limited number of connections.
- Scale reads with caching and read replicas (accepting replication lag); scale writes with partitioning or sharding.""",
    ),
    Card(
        "caching-strategies", "database", "Caching strategies",
        "cache caching redis memcached cache aside write through write back ttl eviction lru "
        "cache invalidation stampede thundering herd",
        """- Cache-aside: the app checks the cache, falls back to the database on a miss, then fills the cache. The most common pattern.
- Write-through writes cache and database together (consistent, slower writes); write-back writes to cache first and flushes later (fast, risk of loss).
- Eviction: LRU or LFU when memory is full; TTLs bound staleness.
- Hard problems: invalidation (stale data) and stampedes, where many requests miss at once; use request coalescing, jittered TTLs or early refresh.
- Cache only what is read often and costly to compute.""",
    ),
]
