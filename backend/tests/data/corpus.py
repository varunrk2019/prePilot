"""Labeled utterances for question-detector accuracy tests.

(text, acceptable) where acceptable is None for "not a question" or a set of acceptable types.
"""
B, T, C, S, ST = "behavioral", "technical", "coding", "system_design", "small_talk"
ANY_Q = {B, T, C, S}

QUESTIONS: list[tuple[str, set[str]]] = [
    ("Tell me about a time you failed", {B}),
    ("Describe a situation where you disagreed with your manager", {B}),
    ("What is your biggest weakness?", {B}),
    ("Why do you want to work here?", {B}),
    ("Where do you see yourself in five years?", {B}),
    ("Tell me about yourself", {B}),
    ("Give me an example of leadership", {B}),
    ("How do you handle conflict with a coworker?", {B}),
    ("Why are you leaving your current job?", {B}),
    ("What are you most proud of?", {B}),
    ("Tell me about a challenge you overcame", {B}),
    ("Walk me through your resume", {B}),
    ("Why should we hire you?", {B}),
    ("What is the difference between a process and a thread?", {T}),
    ("Explain how garbage collection works in Java", {"java"}),
    ("What happens when you type a URL into the browser?", {T}),
    ("How does HTTPS work?", {T}),
    ("What is a deadlock?", {T}),
    ("Can you explain REST versus GraphQL?", {T}),
    ("How do database indexes work?", {"database"}),
    ("What is the CAP theorem?", {"database", T}),
    ("What is the difference between TCP and UDP?", {T}),
    ("How does a hash map handle collisions?", {T, C}),
    ("Why would you choose Postgres over MongoDB?", {"database"}),
    ("What is dependency injection?", {T, "lld", "java"}),
    ("Write a function to reverse a linked list", {C}),
    ("How would you find two numbers in an array that add up to a target?", {C}),
    ("Implement an LRU cache", {C}),
    ("What is the time complexity of quicksort?", {C}),
    ("Can you write a binary search?", {C}),
    ("Reverse a string in place", {C}),
    ("Write a program to check if a string is a palindrome", {C}),
    ("Design a URL shortener", {S}),
    ("How would you design the Twitter timeline?", {S}),
    ("How would you scale a chat application to a million users?", {S}),
    ("Design a rate limiter", {S}),
    ("What would the architecture of a ride sharing app look like?", {S}),
    ("Do you have any questions for us?", ANY_Q),
    ("Have you worked with Kafka before?", ANY_Q),
    ("Are you comfortable with on-call rotations?", ANY_Q),
    ("Could you tell me more about that project?", ANY_Q),
    ("Would you be open to relocating?", ANY_Q),
    ("When can you start?", ANY_Q),
    ("Which languages do you use day to day?", ANY_Q),
    ("Can you walk me through how you debugged that outage?", ANY_Q),
]

# Small talk is ignored by the app either way, so "not a question" is an acceptable outcome too.
SMALL_TALK: list[tuple[str, set[str | None]]] = [
    ("How are you today?", {ST, None}),
    ("Can you hear me okay?", {ST, None}),
    ("Hi, how's it going?", {ST, None}),
    ("Can you see my screen?", {ST, None}),
    ("Is my audio okay?", {ST, None}),
]

NOT_QUESTIONS: list[str] = [
    "Thanks for joining us today",
    "Okay great",
    "I'll share my screen now",
    "We are a Series B startup building payments infrastructure",
    "That makes sense",
    "Let me tell you a little about the team",
    "I worked on a Kafka migration last year",
    "Please go ahead",
    "So the role is based in Bangalore",
    "Great answer",
    "Yes",
    "Mm hmm",
    "Right, that is what we do",
    "I think that covers it for the technical part",
    "We will get back to you within a week",
    "Our stack is Python and Postgres",
    "The team has about twelve engineers",
    "Nice to meet you",
    "I have been working here for three years",
    "Hold on one second",
]


AI, JAVA, DB, LLD = "ai", "java", "database", "lld"
QUESTIONS += [
    # AI / LLM / agents
    ("What is the difference between LangChain and LangGraph?", {AI}),
    ("What is RAG and how does it work?", {AI}),
    ("How do AI agents work?", {AI}),
    ("Explain the transformer architecture", {AI}),
    ("What is prompt injection and how do you defend against it?", {AI}),
    ("How would you reduce hallucinations in an LLM application?", {AI}),
    ("What is fine tuning and when would you use it over RAG?", {AI}),
    ("What is the Model Context Protocol?", {AI}),
    ("How does tool calling work in LLMs?", {AI}),
    ("What are embeddings?", {AI}),
    ("How would you evaluate a RAG system?", {AI}),
    ("How would you build a multi agent system with LangGraph?", {AI}),
    ("What is the difference between an AI agent and a workflow?", {AI}),
    # Java
    ("How does HashMap work internally in Java?", {JAVA}),
    ("What is the difference between synchronized and volatile in Java?", {JAVA}),
    ("How does Spring Boot auto configuration work?", {JAVA}),
    ("What is the difference between an abstract class and an interface in Java?", {JAVA}),
    ("Explain the Java memory model", {JAVA}),
    ("What are Java streams?", {JAVA}),
    ("How does the JVM manage memory?", {JAVA}),
    # databases
    ("What are ACID properties?", {DB}),
    ("Explain transaction isolation levels", {DB}),
    ("What is the difference between SQL and NoSQL?", {DB}),
    ("What is database normalization?", {DB}),
    ("What is the difference between inner join and left join?", {DB}),
    ("What is a composite index?", {DB}),
    ("How do you optimize a slow SQL query?", {DB}),
    # low-level design
    ("Explain the SOLID principles", {LLD}),
    ("What is the singleton pattern?", {LLD}),
    ("Design a parking lot", {LLD}),
    ("How would you design a vending machine?", {LLD}),
    ("Explain the factory design pattern", {LLD}),
    ("What is the difference between composition and inheritance in object oriented design?", {LLD}),
    # high-level design
    ("Explain the high level design of a notification system", {S}),
    ("How would you design Netflix?", {S}),
    ("How would you design a chat application like WhatsApp?", {S}),
    ("How do you design a system that handles ten thousand requests per second?", {S}),
]
