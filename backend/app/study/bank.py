"""Common interview questions by topic, for the phone study cards and voice practice.

Answers are NOT stored here: they are generated on demand through the same pipeline as live answers
(your résumé, reference cards, interview voice), so they stay personal and consistent.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Topic:
    id: str
    title: str
    qtype: str            # default question type used when answering
    questions: tuple[str, ...]


TOPICS: tuple[Topic, ...] = (
    Topic("ai", "AI, LLMs and agents", "ai", (
        "What is the difference between LangChain and LangGraph?",
        "How do AI agents work?",
        "What is RAG and how would you build one?",
        "How would you evaluate an LLM application?",
        "How do you reduce hallucinations?",
        "What is prompt injection and how do you defend against it?",
        "When would you choose fine-tuning over RAG or prompting?",
        "How does tool calling work?",
        "What is the Model Context Protocol?",
        "How do you control cost and latency in an LLM app?",
        "How would you give an agent memory?",
        "When would you use multiple agents instead of one?",
    )),
    Topic("java", "Java", "java", (
        "How does HashMap work internally in Java?",
        "What is the difference between synchronized and volatile?",
        "How does garbage collection work in Java?",
        "How does ConcurrentHashMap differ from HashMap?",
        "What are Java streams and when would you avoid them?",
        "Why might @Transactional not work in Spring?",
        "Why is String immutable in Java?",
        "What is the difference between an abstract class and an interface?",
        "What are virtual threads?",
        "What is the equals and hashCode contract?",
    )),
    Topic("database", "Databases", "database", (
        "How do database indexes work?",
        "What are ACID properties and isolation levels?",
        "What is the difference between SQL and NoSQL?",
        "What is database normalization?",
        "What is the N+1 query problem?",
        "How do you paginate large result sets efficiently?",
        "What caching strategies do you know?",
        "What is the difference between sharding and replication?",
    )),
    Topic("system_design", "System design", "system_design", (
        "Design a URL shortener.",
        "Design a rate limiter.",
        "How would you design a news feed?",
        "How would you design a chat application?",
        "How would you design a notification system?",
        "How would you design a system that handles ten thousand requests per second?",
        "How do you guarantee ordering in Kafka?",
        "How do you make retries safe with idempotency?",
    )),
    Topic("lld", "Low-level design", "lld", (
        "Explain the SOLID principles.",
        "How do you make a singleton thread-safe?",
        "Design a parking lot.",
        "Design a vending machine.",
        "How would you design an LRU cache class?",
        "Which design patterns have you used and why?",
        "Explain the producer-consumer problem.",
    )),
    Topic("algorithms", "Algorithms and coding", "coding", (
        "How would you solve the two sum problem?",
        "How do you reverse a linked list?",
        "How do you implement binary search?",
        "How would you detect a cycle in a linked list?",
        "How would you find the top k frequent elements?",
        "What is the time complexity of quicksort?",
        "How do you approach a dynamic programming problem?",
        "How would you implement an LRU cache?",
    )),
    Topic("behavioral", "Behavioral", "behavioral", (
        "Tell me about yourself.",
        "What is your biggest weakness?",
        "Tell me about a time you handled a conflict in your team.",
        "Tell me about a time you failed.",
        "Why do you want to work here?",
        "Why are you looking to leave your current job?",
        "Tell me about a project you are proud of.",
        "Tell me about a time you led a technical project.",
        "Tell me about a time you disagreed with your manager.",
        "Where do you see yourself in five years?",
    )),
)

BY_ID = {t.id: t for t in TOPICS}
