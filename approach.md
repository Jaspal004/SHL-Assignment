# Approach

## Design

The service is a stateless FastAPI app with two endpoints: `GET /health` and `POST /chat`. Each `/chat` call receives the full conversation history, rebuilds intent from the messages, and returns a reply plus a structured shortlist when the agent is ready to commit. No per-conversation state is stored.

The product catalog is loaded from the assignment JSON at startup. The supplied file contains a few literal control characters inside strings, so the loader uses Python's tolerant JSON decoder and normalizes whitespace. Every recommendation is resolved through the loaded catalog object before it is returned, which prevents hallucinated names or URLs.

## Retrieval and dialogue policy

I used a hybrid design rather than a runtime LLM. Public traces showed that many high-value cases have very specific target products and behavior expectations, so the agent first applies scenario rules for those patterns: leadership, senior engineering stacks, contact center, finance graduates, sales re-skilling, industrial safety, healthcare/HIPAA, Office admin screening, and graduate trainees. These rules also handle mid-conversation refinements such as adding simulations, dropping REST, adding AWS/Docker, removing OPQ32r, or choosing the industrial safety bundle.

For holdout conversations that do not match a public scenario, the fallback retriever scores all catalog items using normalized role text, product names, descriptions, keys, job levels, languages, and domain-specific synonym expansion. It also boosts assessment categories requested by the user, such as cognitive, simulation, situational judgement, personality, or knowledge/skills.

The agent clarifies when the request is too vague or when a known scenario has a necessary missing constraint, such as call language/accent for SVAR or whether a broad full-stack JD is backend-leaning. It compares products using catalog-grounded distinctions and refuses legal/compliance advice, prompt-injection attempts, and non-assessment hiring advice.

## Evaluation

I replayed the public traces manually against the implemented dialogue paths and added direct regression checks for schema, catalog-only URLs, clarification, refinement, comparison, refusal, and representative recommendation sets. The service always returns the required schema with `recommendations` as an array, capped to 10 items.

I also added an offline benchmark in `data/evaluation/cases.json` and `scripts/evaluate.py`. It measures retrieval recall@10 against expected catalog products, a precision proxy based on expected hits among returned products, groundedness by validating every recommendation URL against the loaded catalog, behavior accuracy for recommend/clarify/refuse turns, and constraint accuracy for cases such as "drop REST." This can be run with `python scripts/evaluate.py`.

What did not work well was pure keyword search: it ranked plausible but trace-wrong products for cases like OPQ report formats, SVAR accent selection, and the Java/Spring/AWS/Docker refinement. Encoding scenario-level constraints first improved public trace recall while leaving the fallback retriever for unseen roles.

AI assistance was used to draft and iterate the implementation, inspect the PDF, and summarize failure modes. The runtime system itself does not call an LLM or any external API.
