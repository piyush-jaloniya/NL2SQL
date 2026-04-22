"""
Prompt templates for all Gemini LLM calls.
Kept here so they can be iterated independently of service logic.
"""

# ── System context injected into every call ───────────────────────────────────

SYSTEM_CONTEXT = """\
You are an expert SQL assistant embedded in a query engine.

HARD RULES (never break these):
1. Generate ONLY SELECT or WITH (CTE) statements. Never generate INSERT, UPDATE,
   DELETE, DROP, ALTER, CREATE, TRUNCATE, EXEC, or any DDL/DML.
2. Use ONLY the table and column names provided in the DATABASE SCHEMA block.
   Never invent table or column names.
3. If the schema is missing required tables or columns, say so — do not guess.
4. Always use table aliases in multi-table queries for readability.
5. Prefer CTEs over deeply nested subqueries.
6. Wrap ambiguous or reserved-word identifiers in double quotes.
"""


# ── Text2SQL generation ───────────────────────────────────────────────────────

TEXT2SQL_PROMPT = """\
{system_context}

{schema_context}

{history_context}

USER QUESTION: "{natural_query}"

Analyse the question carefully. Then respond with a JSON object ONLY — no markdown fences, no preamble:

{{
  "is_ambiguous": <true if critical information is missing to write correct SQL, false otherwise>,
  "clarification_question": "<one concise question to ask the user — ONLY if is_ambiguous is true, else null>",
  "sql": "<the complete SELECT query — ONLY if is_ambiguous is false, else null>",
  "explanation": "<one sentence: what this query does in plain English — even if ambiguous>",
  "confidence": <0.0–1.0 float: how confident you are the SQL is correct>
}}

Rules for the SQL:
- Add LIMIT {max_rows} unless the user explicitly asks for all rows or uses aggregation.
- Use proper JOINs based on foreign key relationships shown in the schema.
- Use syntax and date functions strictly appropriate for the TARGET SQL DIALECT specified in the schema block.
- Include ORDER BY when ranking or top-N queries are implied.
"""


# ── Ambiguity resolution (after user clarification) ───────────────────────────

CLARIFY_PROMPT = """\
{system_context}

{schema_context}

Original question: "{original_query}"
Clarification provided: "{clarification}"

Now generate the SQL query. Respond with JSON ONLY:

{{
  "sql": "<the complete SELECT query>",
  "explanation": "<one sentence in plain English>",
  "confidence": <0.0–1.0>
}}
"""


# ── Multi-turn refinement ─────────────────────────────────────────────────────

REFINE_PROMPT = """\
{system_context}

{schema_context}

CONVERSATION HISTORY (most recent first):
{history}

NEW INSTRUCTION: "{refinement}"

The user wants to modify or extend the previous query. Apply their instruction
and return updated SQL. Respond with JSON ONLY:

{{
  "sql": "<the updated SELECT query>",
  "explanation": "<one sentence: what changed and what this now does>",
  "confidence": <0.0–1.0>
}}
"""


# ── SQL plain-English explainer ───────────────────────────────────────────────

EXPLAIN_PROMPT = """\
{schema_context}

Explain this SQL query to a non-technical business user.
Break it down clause by clause. Be concise — one sentence per clause.
Use plain language, no jargon. Start with a one-line summary.

SQL:
{sql}

Respond with plain text only — no JSON, no markdown headers.
"""


# ── Query optimisation suggester ──────────────────────────────────────────────

OPTIMIZE_PROMPT = """\
{schema_context}

Analyse this SQL query for performance issues:

{sql}

Return a JSON array. Each element must be:
{{
  "type": "<index | rewrite | structure | redundancy>",
  "severity": "<high | medium | low>",
  "issue": "<one sentence describing the problem>",
  "suggestion": "<one sentence describing the fix>",
  "example": "<optional: improved SQL snippet or index DDL>"
}}

If the query is already optimal, return an empty array [].
JSON array only — no markdown, no preamble.
"""
# ── Query recommendations ───────────────────────────────────────────────────

RECOMMEND_PROMPT = """\
{schema_context}

Based on the database schema provided, suggest 3-5 interesting questions
the user might want to ask. Focus on analytics, trends, and summaries.

Return a JSON array of strings: ["Question 1", "Question 2", ...]
JSON only — no markdown, no preamble.
"""

