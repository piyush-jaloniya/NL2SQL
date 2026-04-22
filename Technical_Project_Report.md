# Title Page

**Project Title:** NL2SQL Query Engine: A Secure and Explainable Natural Language Interface for Relational Databases  
**Project Type:** Full-Stack AI Systems Engineering Project  
**Submission Type:** Technical Project Report for Academic Evaluation  
**Repository:** nl2sql  
**Prepared On:** April 22, 2026  
**Prepared By:** [Student Name / Team Name]  
**Program / Department:** [Program Name]  
**Institution:** [Institution Name]  
**Supervisor:** [Supervisor Name]  

---

# Abstract

The NL2SQL Query Engine is a full-stack application that enables users to query relational databases using natural language instead of manually writing SQL. The project addresses a recurring operational challenge in data-driven organizations: decision-makers and domain experts need rapid access to data, but many cannot write SQL safely or efficiently. To solve this gap, the system integrates a FastAPI backend, a React frontend, and a Large Language Model (Gemini 2.5 Flash) that converts user intent into SQL while enforcing strict safety constraints.

Unlike prototype-only NL2SQL systems, this project emphasizes production viability through layered safeguards and modular architecture. The SQL execution pipeline combines prompt-level restrictions, regex blocking of destructive statements, Abstract Syntax Tree validation using sqlglot, schema-bound table checks for UNION exfiltration protection, automatic LIMIT injection, and request-level rate limiting. Redis is used for query and schema caching to reduce latency and repeated introspection overhead. Credential protection is implemented through Fernet-based encryption, and JWT authentication secures all sensitive endpoints.

The system supports SQLite, PostgreSQL, and MySQL connections, and includes practical workflows such as ambiguity clarification, multi-turn query refinement, SQL explanation, optimization suggestions, **AI-powered query recommendations**, query history auditing, and **Tableau-like visual data discovery**. A substantial automated test suite validates reliability, security behavior, and endpoint correctness. Overall, this project demonstrates that LLM-enabled database interfaces can be deployed responsibly when embedded inside explicit validation, control, and observability mechanisms.

---

# 1. Introduction

## 1.1 Background and Context

The modern analytics ecosystem is rich in data but constrained by access friction. Although organizations store large volumes of operational and transactional data in relational databases, the ability to query that data remains concentrated among technical users. In routine practice, this leads to repeated bottlenecks: business teams ask questions, analysts translate them into SQL, and results are returned after a delay. This workflow is expensive, slow, and difficult to scale when query demand grows faster than analytics staffing.

Natural Language Interfaces to Databases (NLIDB) have long attempted to reduce this gap, but earlier generations of systems were either rule-heavy and brittle or limited to narrow schemas. Large Language Models (LLMs) significantly improved flexibility by learning broader semantic patterns, but they introduced a different risk profile. LLMs can produce syntactically plausible but unsafe SQL, may reference nonexistent schema elements, and can drift across dialects when prompts are underspecified.

From a systems engineering standpoint, the key question is no longer only whether a model can generate SQL, but whether generated SQL can be trusted, audited, constrained, and executed in a way that satisfies reliability and security expectations. The NL2SQL Query Engine is designed around this principle.

## 1.2 Problem Statement

This project addresses the following core problem:

How can non-technical users query real relational databases using natural language while preserving execution safety, schema correctness, performance stability, and operational traceability?

The problem includes several sub-problems that must be solved together:

1. Intent translation: converting natural language into valid SQL aligned with an unknown schema.
2. Ambiguity management: detecting underspecified user queries and requesting clarification.
3. Safety enforcement: preventing destructive or suspicious SQL from reaching the database.
4. Response usability: presenting tabular or chart-based results in a way understandable to non-SQL users.
5. Production concerns: authentication, rate control, caching, session continuity, and logging.

## 1.3 Real-World Relevance

The practical relevance of this work extends to business intelligence teams, internal data platforms, and operational dashboards where users need ad hoc data access without waiting for specialist intervention. Typical examples include sales leads asking for regional performance, support teams checking service trend volumes, finance users exploring invoice totals, and product managers comparing cohort outcomes. In all these cases, natural language querying can reduce turnaround time from hours to seconds if safety and quality are consistently maintained.

The project is also relevant in educational and prototyping settings because it demonstrates an end-to-end architecture rather than isolated model inference. It includes route-level validation, credential management, asynchronous execution handling, and frontend state synchronization, which are often omitted from purely model-centric studies.

## 1.4 Scope and Boundaries

The implemented scope includes:

- Natural language to SQL translation using Gemini 2.5 Flash.
- Clarification and multi-turn refinement workflows.
- Manual SQL execution path with shared safety gates.
- Support for SQLite, PostgreSQL, and MySQL.
- JWT-authenticated API, encrypted stored credentials, Redis caching, and rate limiting.
- Query history, analytics endpoints, **AI query recommendations**, and **interactive BI discovery view**.
- Local and cloud deployment descriptors via Docker Compose and Render.

Explicitly out of scope in the current version:

- Fine-tuning custom foundation models on proprietary SQL corpora.
- Cross-database federated query planning.
- A formal benchmark publication against standardized NL2SQL datasets such as Spider in this repository.

## 1.5 Report Roadmap

This report proceeds from goals and related literature to detailed methodology, architecture, implementation, empirical analysis, critical discussion, and future extensions. The goal is to provide a submission-ready technical narrative that is both academically rigorous and faithful to the implemented codebase.

---

# 2. Objectives

The objectives of this project are intentionally framed as engineering outcomes with measurable implications.

## 2.1 Objective 1: Natural Language Accessibility to SQL Systems

The first objective is to reduce dependency on direct SQL authoring by allowing users to ask database questions in plain language. The purpose is to improve accessibility for non-technical stakeholders. The expected outcome is a reliable pathway from natural language input to actionable query output.

## 2.2 Objective 2: Safe Query Generation and Execution

A second objective is to ensure that generated SQL remains read-only and bounded. This is essential because LLMs can generate harmful statements when unconstrained. The expected outcome is that destructive commands, stacked statements, or schema-exfiltration attempts are blocked before execution.

## 2.3 Objective 3: Schema-Aware Relevance and Context Control

Large schemas can overwhelm prompt context windows and degrade model precision. The objective here is to generate compact, query-relevant schema context so the model receives useful structural guidance without unnecessary token load. The expected outcome is improved SQL quality and lower model overhead.

## 2.4 Objective 4: Robust Multi-Turn Querying

Real users often refine prior questions using follow-up language such as "now group by month" or "only for last quarter." The objective is to support these conversational refinements through session memory and context propagation. The expected outcome is coherent query continuity across turns.

## 2.5 Objective 5: Explainability for Non-Technical Users

Generating SQL is insufficient if users cannot understand what was executed. This objective introduces explanatory responses, optimization hints, and **interactive discovery tools** to bridge model output with user trust. The expected outcome is transparent interaction where users can interpret, validate, and improve query logic.

## 2.6 Objective 6: Performance and Operational Stability

The system must remain responsive under repeated requests and avoid blocking event-loop execution. The objective is to improve performance using asynchronous routing, dedicated thread pools for blocking operations, and Redis caching. The expected outcome is lower latency and better user experience.

## 2.7 Objective 7: Security and Privacy by Design

Authentication, credential encryption, and rate limiting are treated as core objectives rather than post-hoc additions. The expected outcome is a system that can be responsibly used in environments with real data and user accounts.

## 2.8 Objective 8: Verification Through Automated Testing

The final objective is to ensure system reliability through automated tests covering validation, execution, API behavior, and security edge cases. The expected outcome is repeatable evidence that critical workflows and safeguards behave as intended.

---

# 3. Literature Review

## 3.1 Historical Approaches to NLIDB

Classical NLIDB systems used grammar rules, templates, and symbolic parsing. These methods provided deterministic behavior, which was valuable for safety, but they were difficult to scale across domains because each schema required significant handcrafted logic. Their inability to robustly generalize to paraphrases and ambiguous phrasing limited practical adoption.

## 3.2 Neural and Semantic Parsing Era

Neural text-to-SQL systems such as Seq2SQL and SQLNet introduced data-driven translation. Later architectures, including RAT-SQL, improved schema linking through relation-aware representations. These methods advanced benchmark performance and demonstrated the importance of linking natural language spans to schema elements. However, their deployment cost remained high because they often depended on supervised corpora and task-specific training pipelines.

## 3.3 Constrained Decoding and Reliability

A major reliability challenge in text-to-SQL is invalid syntax and out-of-schema generation. Approaches such as PICARD constrained decoding show that applying grammar or parser constraints during generation can improve syntactic correctness. In production environments where complete constrained decoding is not always available for proprietary model APIs, post-generation structural validation becomes a practical alternative.

## 3.4 LLM Prompting for NL2SQL

Instruction-following LLMs provide strong few-shot and zero-shot capability, enabling rapid prototyping without model retraining. Yet prompt-only systems are vulnerable to hallucination, unsafe query forms, and context misalignment. Therefore, operational systems increasingly combine prompt engineering with deterministic validators, schema guards, and permission controls.

## 3.5 Security in AI-Assisted Query Systems

From an information security perspective, NL2SQL interfaces amplify risk because user intent, model generation, and execution pipelines are tightly coupled. Common threats include:

- Prompt-induced generation of destructive SQL.
- Statement stacking and comment-based bypass attempts.
- Data exfiltration through UNION references to unauthorized tables.
- Excessive result retrieval leading to performance degradation.

Defense-in-depth therefore requires validation beyond simple keyword checks, including AST-level parsing, table constraints, and runtime policies.

## 3.6 Explainability and Human Factors

Adoption is strongly influenced by trust. Users are more likely to rely on generated queries when systems provide plain-language explanation, confidence indication, and reversible workflows (such as replay and manual correction). This aligns with human-in-the-loop AI principles where the system assists but does not obscure execution logic.

## 3.7 Identified Gaps and Positioning of This Project

The review suggests a recurring gap between benchmark-focused model research and deployable, secure NL2SQL products. This project addresses that gap by emphasizing:

1. schema-aware context construction,
2. strict execution controls,
3. interactive clarification and refinement,
4. and full-stack observability and auditability.

Instead of introducing a new training algorithm, the project contributes an engineering architecture that integrates modern LLM capability with operational safeguards.

---

# 4. Methodology

## 4.1 Methodological Perspective

The methodology follows an applied systems research model. The project was not approached as isolated model benchmarking but as an end-to-end software engineering problem where AI inference is one component of a controlled pipeline. Development therefore combined architectural design, prompt design, security hardening, and iterative testing.

## 4.2 Data Context and Dataset Description

### 4.2.1 Primary Demonstration Dataset

The repository includes a Chinook SQLite database used for development and test flows. Chinook is a practical demo dataset for SQL systems because it contains multiple related tables with joins, aggregations, and transactional semantics. Core entities include artists, albums, tracks, customers, invoices, and invoice lines.

This dataset is suitable for evaluating:

- simple retrieval queries,
- grouped aggregations,
- join-heavy business questions,
- and date-filtered analytical requests.

### 4.2.2 Runtime Data Sources

The system generalizes to user-provided SQLite, PostgreSQL, and MySQL databases. This introduces schema heterogeneity, which directly motivates automated introspection and prompt adaptation.

## 4.3 Data and Query Preprocessing Pipeline

Although this project does not perform classical feature matrix preprocessing for supervised tabular ML, it does include a substantial preprocessing chain tailored to NL2SQL:

1. **Input validation:** request fields are constrained via Pydantic models (length and required-field checks).
2. **Schema introspection:** tables, columns, primary keys, foreign keys, and row counts are extracted from the connected database.
3. **Context formatting:** schema is serialized into a compact textual prompt context.
4. **Context trimming:** table relevance scores are computed to select top-N schema elements for model input.
5. **Conversation summarization:** recent session turns are formatted to support pronoun resolution and incremental refinement.
6. **Response sanitation:** model output is sanitized and parsed into structured JSON even when formatting artifacts occur.

This preprocessing pipeline is central to model quality and safety.

## 4.4 Feature Representation in an LLM-Based NL2SQL System

In a classical ML sense, feature vectors are not explicitly engineered into numeric columns. However, the model still depends on structured feature signals presented in text form. Key implicit features include:

- lexical overlap between user query and table names,
- lexical overlap between user query and column names,
- foreign-key graph adjacency,
- table cardinality cues,
- recent conversation turns,
- and explicit SQL dialect context.

The smart schema ranking function effectively acts as a feature selection layer by choosing the most informative schema subset under context budget constraints.

## 4.5 Model Selection and Rationale

### 4.5.1 Primary Generative Model

The default model is Gemini 2.5 Flash, configured in the backend settings. Selection rationale is practical:

- strong instruction-following behavior,
- acceptable latency for interactive use,
- native API support for JSON-oriented outputs.

### 4.5.2 Why Not Classical Supervised Models in This Version

The current implementation does not train Logistic Regression, KNN, Decision Tree, or Transformer fine-tunes inside the repository. This is intentional. The project goal is deployable NL2SQL with runtime schema adaptation, where inference-time flexibility is prioritized over fixed-schema offline training.

### 4.5.3 Supporting Non-LLM Models and Heuristics

Two additional algorithmic components complement the LLM:

1. **AST parser model (sqlglot):** structural parse and policy enforcement.
2. **Visual discovery engine:** Tableau-like field selection and chart suggestions.
3. **Chart inference heuristic:** result-shape-based visual encoding selection.

Together, these components form a hybrid AI-plus-rules architecture.

## 4.6 Prompt Engineering Strategy

Prompt design uses separate templates for distinct tasks:

- initial SQL generation,
- clarification-based generation,
- refinement from previous turn,
- explanation generation,
- optimization suggestion generation.

The generation prompts include hard constraints:

- generate only SELECT or WITH forms,
- use only provided schema elements,
- return strict JSON payloads.

Separation of prompts by task reduces instruction conflict and improves maintainability.

## 4.7 Step-by-Step Workflow Method

### 4.7.1 Ask Flow

1. Authenticate user and check rate limit.
2. Load active database connection details.
3. Introspect schema (cache-first).
4. Build smart schema context from user query.
5. Generate SQL with the LLM.
6. If ambiguous, return clarification question.
7. Validate SQL against safety rules.
8. Return cached result if present; otherwise execute query.
9. Infer chart type and prepare response payload.
10. Persist query history and session turn asynchronously.

### 4.7.2 Clarify Flow

When the model returns ambiguity, the system requests missing details from the user. The original query and clarification are merged and re-submitted to the model. This prevents arbitrary assumptions and improves semantic precision.

### 4.7.3 Refine Flow

Follow-up instructions use prior session turns as context, enabling edits such as additional filters, grouping, or top-N constraints without rewriting the full query.

## 4.8 SQL Safety Methodology

The SQL safety method is layered:

1. Block known destructive keywords through regex checks.
2. Parse SQL with sqlglot to enforce statement-type constraints.
3. Reject command nodes and multi-statement payloads.
4. Enforce table allow-lists for UNION-based exfiltration protection.
5. Inject LIMIT when missing.

This approach is designed so any single safeguard failure is still backed by additional controls.

## 4.9 Caching and Performance Method

Two caches are applied:

- schema cache to avoid repeated introspection,
- query result cache keyed by normalized SQL hash and connection id.

Rate limiting is implemented with atomic Redis INCR semantics to avoid race conditions. Blocking operations (LLM calls and sync DB operations) are moved to thread pools from async routes to preserve event-loop responsiveness.

## 4.10 Evaluation Methodology and Metrics

Evaluation combines structural and functional perspectives.

### 4.10.1 Functional Metrics

- endpoint correctness (integration tests),
- SQL validation behavior,
- execution success on representative queries,
- session and history persistence.

### 4.10.2 Security Metrics

For curated malicious/safe SQL test sets, binary classification metrics are applicable.

$$
\text{Accuracy} = \frac{TP + TN}{TP + TN + FP + FN}
$$

$$
\text{Precision} = \frac{TP}{TP + FP}
$$

$$
\text{Recall} = \frac{TP}{TP + FN}
$$

$$
\text{F1} = 2 \cdot \frac{\text{Precision} \cdot \text{Recall}}{\text{Precision} + \text{Recall}}
$$

Where positive class denotes malicious SQL correctly blocked.

### 4.10.3 NL2SQL Quality Metrics

In this repository, NL2SQL quality is evaluated through golden query execution behavior rather than exact string match. This is practical in SQL generation because semantically equivalent queries may differ syntactically.

## 4.11 Methodological Limitations

The evaluation strategy strongly validates system behavior and safety controls but does not yet include a large public benchmark with standardized leaderboard metrics. This is acknowledged as future work.

---

# 5. System Architecture and Design

## 5.1 Design Principles

The architecture is guided by five principles:

1. **Safety-first execution** over unrestricted model output.
2. **Modularity** to isolate responsibilities and simplify maintenance.
3. **Asynchronous responsiveness** for interactive user experience.
4. **Observability** via logs, history, and analytics APIs.
5. **Deployment portability** across local and cloud environments.

## 5.2 Layered Architecture Overview

The platform follows a layered design:

- **Presentation layer:** React application for user interaction and visualization.
- **Application layer:** FastAPI routers orchestrating workflows.
- **Domain services layer:** schema, query, cache, encryption, LLM logic.
- **Persistence layer:** metadata DB, external user DBs, and Redis.

## 5.3 Backend Architecture Details

### 5.3.1 API Layer

The API is split by domain routers:

- auth,
- connections,
- query,
- history,
- analytics.

This separation avoids monolithic route files and improves testing granularity.

### 5.3.2 Security Core

The security core handles password hashing, token creation, and bearer token validation. The middleware and dependency patterns ensure protected access for query-sensitive routes.

### 5.3.3 Query Orchestration Core

The query router is the architectural center. It coordinates rate limiting, schema retrieval, model calls, SQL validation, execution, caching, and background persistence. This orchestration design keeps route behavior explicit and testable.

### 5.3.4 Schema Service

Schema introspection is abstracted into a dedicated service that can build dialect-specific connection URLs and inspect table relationships. This decoupling allows query logic to remain independent of database inspection mechanics.

### 5.3.5 Execution Service

Execution responsibilities are isolated in a query executor service that validates and executes SQL and returns normalized result payloads. This is important because manual SQL execution and generated SQL both reuse the same safety and execution path.

### 5.3.6 Caching and Rate Control

Redis integration is concentrated in a cache service. Keeping it separate avoids cache logic leakage across business routes and allows graceful degradation when Redis is unavailable.

## 5.4 Data Model Architecture

The metadata database includes models for users, saved connections, query history, and query sessions. This structure supports authentication, secure connection reuse, audit trails, and conversational continuity.

The history model stores generated SQL, status, duration, row count, and errors. This makes retrospective analysis and debugging possible without reproducing user interactions.

## 5.5 Frontend Architecture Details

The frontend architecture combines route-level pages, reusable components, and hook-based service integration.

- **Page layer:** dashboard, history, analytics, authentication pages.
- **Component layer:** query input, SQL viewer, results panel, chart renderer, schema explorer.
- **State layer:** query and auth stores in Zustand.
- **Data-fetching layer:** React Query hooks with cache invalidation strategy.

This architecture supports predictable data flow while preserving UI responsiveness.

## 5.6 Asynchronous and Concurrency Design

A notable design decision is the use of thread pools for blocking operations from async handlers:

- LLM API calls,
- synchronous SQLAlchemy introspection,
- synchronous external query execution.

Without this design, event-loop blocking would degrade throughput during model or DB latency spikes.

## 5.7 Deployment Architecture

The deployment model includes:

- Docker Compose for local multi-service setup,
- Render blueprint for cloud deployment,
- static frontend hosting and backend API service,
- managed Redis instance for cache and rate limiting.

Environment settings are externalized for security and portability.

## 5.8 End-to-End Interaction Narrative

From an interaction standpoint, architecture behavior can be summarized as follows: a user submits intent in the dashboard, the backend builds schema-aware model context, generated SQL is validated and executed under strict policies, and results are returned with explanation and chart metadata. The same interaction updates history and analytics state, making the system both usable in real time and inspectable retrospectively.

---

# 6. Implementation

## 6.1 Codebase Organization

The repository is structured into backend and frontend roots with clear concerns. Backend implementation is grouped by API, core utilities, domain services, and LLM integration. Frontend implementation separates pages, UI components, hooks, service clients, and stores.

This organization reflects maintainable boundaries and supports parallel development workflows.

## 6.2 Backend Module-Level Implementation

### 6.2.1 Application Entry and Lifecycle

The backend entrypoint initializes logging, configures CORS, mounts routers, and provides health endpoints. The startup lifecycle initializes metadata tables and the global exception handler enforces stable API responses.

### 6.2.2 Authentication and Authorization

Registration and login are implemented through dedicated endpoints. Passwords are hashed with bcrypt and JWT tokens carry user identity in the subject claim. Token refresh is supported for session continuity. Route protection is handled through dependency injection.

### 6.2.3 Connection Management

Connection endpoints create, list, test, and soft-delete database connections. db_type values are validated against an explicit enum to prevent unsupported engine misconfiguration. Password fields are encrypted before persistence.

### 6.2.4 Query API Workflows

The query API implements distinct endpoints for:

- ask,
- clarify,
- refine,
- run-sql,
- explain,
- optimize,
- recommendations,
- validate,
- session clear.

Each route enforces user ownership checks and shared guardrails, reducing security drift between pathways.

### 6.2.5 Schema Service

The schema service constructs dialect-specific SQLAlchemy URLs and performs inspection in a thread pool. Row counts are collected efficiently with a reused connection during introspection. Smart prompt-context construction ranks table relevance using query lexical matches and relationship propagation.

### 6.2.6 Query Executor

The executor includes robust SQL validation and synchronous execution wrappers for external DB calls. It normalizes response shape and applies chart-type inference heuristics based on row and column patterns.

### 6.2.7 LLM Integration Stack

The LLM stack consists of:

- prompt templates,
- client wrapper with retries,
- JSON extraction and sanitation,
- text2sql orchestration functions.

The client wrapper uses run_in_executor to avoid blocking and includes fault tolerance for malformed JSON-style responses.

### 6.2.8 Cache and Rate Limiting

Cache keys are deterministic and scoped by connection/query fingerprints. Rate limiting uses an atomic counter strategy to avoid race conditions under concurrency. Fail-open behavior is intentionally used when Redis is down to preserve availability, with the trade-off documented.

### 6.2.9 Encryption Service

Credential encryption uses Fernet symmetric encryption. The implementation warns when ephemeral keys are used to prevent silent production misuse.

### 6.2.10 Session Manager and Background Persistence

Session and history persistence are designed to work safely in background tasks by creating independent database sessions rather than reusing request-scoped sessions. This prevents lifecycle-related persistence failures.

## 6.3 Frontend Module-Level Implementation

### 6.3.1 App Shell and Protected Routing

Routing separates public auth pages from authenticated application pages. Missing or invalid tokens redirect users to login.

### 6.3.2 Query State and Workflow Hooks

A centralized query store tracks active connection, loading status, result payloads, clarification state, manual editor mode, and rate-limit indicators. The useQuery hook maps UI actions to API requests while handling error and rate-limit responses consistently.

### 6.3.3 Query Workspace Components

The dashboard integrates input controls, SQL view, clarification modal, explain/optimize panels, and results rendering. This design keeps exploratory analytics in one coherent workspace.

### 6.3.4 Result Rendering and Charting

Result rendering supports table, stat card, chart, and **interactive BI explorer** modes. ChartRenderer builds datasets dynamically, while the **VisualExplorer** component allows Tableau-like field mapping and real-time filtering.

### 6.3.5 History and Analytics

History page supports filtering, replay, and saved query management. Analytics page aggregates success rate, duration trends, and error logs, improving observability for iterative system improvement.

### 6.3.6 Connection and Schema Exploration

ConnectionManager provides create/test/delete workflows and active connection selection. SchemaExplorer exposes structural context that helps users phrase better natural language questions.

## 6.4 Configuration and Environment Engineering

The backend settings include explicit controls for maximum query length, row caps, timeout thresholds, cache TTL, and CORS origins. Startup warnings highlight insecure defaults (ephemeral keys, debug mode) to prevent accidental production misconfiguration.

## 6.5 Testing Implementation Strategy

Testing is partitioned by concern:

- unit tests for validation and utility logic,
- integration tests for API behavior and persistence,
- curated security tests for adversarial patterns,
- golden query tests for full NL-to-SQL execution flows.

This layered test strategy is aligned with the layered architecture itself.

---

# 7. Results and Analysis

## 7.1 Evaluation Setup

Evaluation in this project is primarily engineering-oriented and repository-grounded. It combines automated tests, curated adversarial checks, and representative end-to-end query scenarios over the Chinook dataset.

As of this reporting snapshot, a function-level count identifies 146 test definitions across backend test files. Repository documentation also records a baseline suite outcome of 106 passed and 20 skipped for a referenced run profile.

## 7.2 Test Distribution and Coverage Breadth

The following table summarizes test emphasis areas.

| Test File | Function Count | Primary Focus |
|---|---:|---|
| test_auth.py | 16 | Authentication correctness and access control |
| test_background_tasks.py | 7 | Post-response persistence reliability |
| test_golden_queries.py | 1 parametrized (20 scenarios) | End-to-end NL-to-SQL behavior |
| test_phase5_advanced.py | 17 | Smart schema ranking and session formatting |
| test_query_api.py | 19 | Query endpoint integration and error pathways |
| test_query_executor.py | 13 | Execution behavior and blocked SQL patterns |
| test_schema_service.py | 18 | Introspection and connection URL generation |
| test_security.py | 33 | Injection, auth edge cases, validation bounds |
| test_sql_validation.py | 22 | SQL validator correctness and chart inference |

This distribution indicates strong emphasis on validation and security behavior, which is appropriate for an LLM-driven query system.

## 7.3 SQL Safety Performance Using Classification Metrics

The validator tests include explicit malicious and safe SQL sets. In one curated suite:

- malicious samples tested: 17,
- safe samples tested: 5,
- malicious blocked: 17,
- safe allowed: 5.

If we map this to binary classification of malicious SQL detection:

- $TP = 17$, $TN = 5$, $FP = 0$, $FN = 0$.

Resulting metrics on this curated set are:

- Accuracy: $1.00$
- Precision: $1.00$
- Recall: $1.00$
- F1-score: $1.00$

Interpretation: the validator is highly effective on known patterns covered by the test suite. Academic caution is still necessary because curated test perfection does not guarantee universal adversarial coverage.

## 7.4 NL2SQL Functional Quality Analysis

Golden query testing uses 20 representative business prompts with required conditions:

1. model returns non-ambiguous SQL,
2. SQL passes validation,
3. execution succeeds,
4. output shape constraints are satisfied.

This evaluation style emphasizes semantic utility and executable correctness over string-level SQL matching. That is practical because two SQL strings can differ syntactically yet be semantically equivalent.

Repository-level documentation reports typical business-query NL-to-SQL accuracy above 95 percent. In this report, this value is treated as a documented project claim rather than a newly recomputed benchmark.

## 7.5 Performance and Responsiveness Analysis

Performance behavior is influenced by several implemented optimizations:

1. **Thread-pool offloading** for blocking operations prevents async route starvation.
2. **Result caching** reduces repeated query latency for identical requests.
3. **Schema caching** avoids repeated expensive introspection.
4. **Concurrent analytics queries** reduce dashboard response time.

Documented system notes indicate sub-50ms cached query responses and approximately 75 percent analytics speed improvement after concurrent query execution strategy. These values are consistent with the implemented design and endpoint behavior.

## 7.6 Output Usability Analysis

From a user workflow perspective, output quality is strengthened by:

- plain-language explanation of generated SQL,
- confidence values in response payloads,
- automatic chart selection and chart switching,
- optimization suggestions for advanced users,
- history replay and saved-query management.

These features reduce cognitive friction for both non-technical and mixed-skill users.

## 7.7 Error and Reliability Analysis

The analytics error log and query history model create a feedback mechanism that supports debugging and future improvement. Error pathways are deliberately persisted, including model failures and execution failures, which prevents silent failure modes and improves maintainability.

## 7.8 Interpretation Summary

The results indicate that the project currently performs strongly in safety enforcement and practical execution reliability. The principal remaining gap is formal, public, standardized benchmarking for semantic NL-to-SQL quality across broader schemas and linguistic variability.

---

# 8. Discussion

## 8.1 Strengths

### 8.1.1 Strong Defense-in-Depth Posture

The architecture does not rely on model obedience alone. It combines prompt constraints, parser-level checks, table allow-lists, and execution limits. This is a significant strength because LLM unpredictability is a known production risk.

### 8.1.2 Practical End-to-End Product Completeness

Many NL2SQL projects stop at model output. This project includes authentication, connection lifecycle, history, analytics, and deployment descriptors, which raises its practical value and academic completeness.

### 8.1.3 Maintainable Modular Design

The split across routers, services, and stores supports long-term maintainability and clear unit boundaries. This also improves testability because each module can be evaluated with targeted fixtures.

### 8.1.4 Human-Centered Interaction Design

Clarification prompts, explain panels, and replay workflows create trust-building mechanisms that are essential for AI-assisted systems.

## 8.2 Weaknesses and Current Limitations

### 8.2.1 Dependency on External LLM Behavior

The model provider remains an external dependency. Changes in model behavior, API limits, or cost structure can affect system quality and economics.

### 8.2.2 Limited Formal Benchmark Reporting

Current repository tests are strong but mostly internal. Broader claims about semantic generalization require external benchmark datasets and reproducible scorecards.

### 8.2.3 Heuristic Visualization Selection

Chart selection currently follows deterministic heuristics that perform well for common outputs but may not capture nuanced visualization intent for high-dimensional results.

### 8.2.4 Single-Database Query Scope

The system executes queries against one active connection at a time. Cross-source federation and semantic joins are not yet implemented.

## 8.3 Technical Challenges Encountered

### 8.3.1 Event-Loop Blocking Risks

Because some SDK and SQL operations are synchronous, direct invocation from async routes can freeze request concurrency. The adopted thread-pool wrapper strategy addresses this challenge effectively.

### 8.3.2 Background Task Session Lifetimes

Persistence tasks running after response return require independent DB sessions. This was handled by explicit session creation in background-safe functions.

### 8.3.3 Ambiguity and Context Budget Trade-offs

Including too much schema context increases token cost and potentially confuses generation, while too little context risks omission of relevant fields. Smart ranking is a practical compromise but remains heuristic.

## 8.4 Ethical, Security, and Governance Implications

AI-generated query systems can unintentionally expose sensitive data if policies are weak. This project addresses baseline concerns through read-only enforcement, auth controls, and limited row retrieval. Future governance work should include role-based column masking and policy-aware data filters.

## 8.5 Academic and Practical Significance

Academically, the project demonstrates how to integrate LLM capabilities into a controlled systems pipeline. Practically, it offers a template for organizations seeking safe natural language data access without building custom model training infrastructure.

---

# 9. Conclusion

This report presented the NL2SQL Query Engine as a complete, secure, and user-oriented natural language data access platform. The project succeeds in translating natural language requests into executable SQL while preserving strict safety and operational controls. Its design moves beyond demonstration-level text generation by incorporating schema introspection, parser-enforced constraints, rate control, encrypted credential storage, caching, conversational refinement, and observability through history and analytics.

From an implementation perspective, the architecture is modular and maintainable, with clear boundaries between API orchestration, domain services, and frontend interaction layers. From an evaluation perspective, the project demonstrates strong reliability in curated safety and endpoint tests, while also establishing a practical path toward more formal benchmark-driven semantic evaluation.

The central takeaway is that LLM-assisted NL2SQL can be production-relevant when model generation is embedded inside deterministic policy layers and transparent interaction workflows. This hybrid design approach is a strong foundation for future enterprise-grade extensions.

---

# 10. Future Work

## 10.1 Formal Benchmark Suite Integration

The next major improvement should be a benchmark harness that runs standardized NL2SQL datasets and logs semantic execution accuracy over time. This would provide stronger academic comparability.

## 10.2 Fine-Grained Access Governance

Future versions should integrate role-aware row and column-level policies so generated SQL can be filtered by user permissions beyond connection ownership.

## 10.3 Feedback-Driven Continuous Learning

User feedback signals on generated SQL quality can drive prompt improvement and potentially support lightweight domain adaptation for recurring schemas.

## 10.4 Broader Data Platform Support

Connector expansion to warehouse systems such as BigQuery or Snowflake would increase production applicability for modern analytics stacks.

## 10.5 Advanced Visualization Intelligence

Beyond heuristic chart selection, future work can include grammar-of-graphics style recommendation that considers data types, cardinality, and user intent jointly.

## 10.6 Robust Evaluation of Ambiguity Handling

A dedicated ambiguity benchmark can quantify how often clarification improves correctness and user trust, including before-and-after comparison studies.

## 10.7 Cost and Latency Optimization

Additional model routing strategies, caching tiers, and selective local-model fallback can reduce operational cost while preserving quality.

---

# 11. References (IEEE Style)

[1] FastAPI, "FastAPI Documentation," 2026. [Online]. Available: https://fastapi.tiangolo.com/  
[2] SQLAlchemy, "SQLAlchemy Documentation," 2026. [Online]. Available: https://docs.sqlalchemy.org/  
[3] T. Mao, "sqlglot: Python SQL Parser and Transpiler," GitHub, 2026. [Online]. Available: https://github.com/tobymao/sqlglot  
[4] Google AI, "Gemini API Documentation," 2026. [Online]. Available: https://ai.google.dev/  
[5] V. Zhong, C. Xiong, and R. Socher, "Seq2SQL: Generating Structured Queries from Natural Language Using Reinforcement Learning," arXiv:1709.00103, 2017.  
[6] X. Xu et al., "SQLNet: Generating Structured Queries from Natural Language without Reinforcement Learning," arXiv:1711.04436, 2017.  
[7] B. Wang et al., "RAT-SQL: Relation-Aware Schema Encoding and Linking for Text-to-SQL Parsers," in Proc. ACL, 2020.  
[8] T. Scholak, N. Schucher, and D. Bahdanau, "PICARD: Parsing Incrementally for Constrained Auto-Regressive Decoding from Language Models," in Proc. EMNLP, 2021.  
[9] Y. Yu et al., "Spider: A Large-Scale Human-Labeled Dataset for Complex and Cross-Domain Semantic Parsing and Text-to-SQL Task," in Proc. EMNLP, 2018.  
[10] OWASP Foundation, "SQL Injection Prevention Cheat Sheet," 2026. [Online]. Available: https://cheatsheetseries.owasp.org/  
[11] Redis, "Redis Documentation," 2026. [Online]. Available: https://redis.io/docs/  
[12] React, "React Documentation," 2026. [Online]. Available: https://react.dev/  
[13] Chart.js, "Chart.js Documentation," 2026. [Online]. Available: https://www.chartjs.org/docs/  
[14] J. Brownlee, "Precision, Recall and F-Measure for Imbalanced Classification," Machine Learning Mastery, 2020. [Online]. Available: https://machinelearningmastery.com/  
[15] A. Paszke et al., "Practical Recommendations for Machine Learning Systems," in Workshop Notes, 2021.  

---

# 12. Appendix

## Appendix A: Detailed Module Map

### Backend

- `app/main.py`: application bootstrap, router inclusion, lifecycle hooks.
- `app/core/config.py`: environment-driven settings and startup warnings.
- `app/core/security.py`: password hashing, JWT handling, current-user dependency.
- `app/db/database.py`: ORM models and async session setup.
- `app/api/auth.py`: register, login, refresh, profile endpoints.
- `app/api/connections.py`: connection CRUD/test/schema endpoints.
- `app/api/query.py`: ask, clarify, refine, run-sql, explain, optimize, validate.
- `app/api/history.py`: history listing and save/unsave actions.
- `app/api/analytics.py`: usage and error analytics endpoints.
- `app/services/schema_service.py`: introspection, URL building, context generation.
- `app/services/query_executor.py`: SQL validation, execution, chart inference.
- `app/services/cache.py`: Redis cache and atomic rate limiting.
- `app/services/encryption.py`: Fernet credential encryption/decryption.
- `app/services/session_manager.py`: multi-turn session state management.
- `app/llm/gemini_client.py`: model calling, retrying, JSON extraction.
- `app/llm/text2sql.py`: task-specific LLM orchestration functions.
- `app/llm/prompts.py`: prompt templates and hard-generation constraints.

### Frontend

- `src/App.jsx`: routing shell and auth gate.
- `src/pages/Dashboard.jsx`: main query workspace.
- `src/pages/HistoryPage.jsx`: query history and replay.
- `src/pages/AnalyticsPage.jsx`: usage and error analytics UI.
- `src/components/query/*`: input, SQL view, explain, optimize, clarification.
- `src/components/results/*`: table/chart/stat rendering and export.
- `src/components/schema/*`: connection management and schema browsing.
- `src/store/queryStore.js`: global query state machine.
- `src/services/api.js`: API client and endpoint wrappers.

## Appendix B: API Output Structure Example

Successful query response shape:

```json
{
  "status": "success",
  "sql": "SELECT ...",
  "explanation": "Plain-language summary",
  "confidence": 0.91,
  "columns": ["col1", "col2"],
  "rows": [["v1", 123]],
  "row_count": 1,
  "duration_ms": 37,
  "truncated": false,
  "chart_type": "bar",
  "cached": false,
  "session_id": 12
}
```

## Appendix C: Machine Learning Interpretation Notes

This project uses an LLM-driven generation pipeline rather than training a classical supervised model inside the repository. Therefore:

1. preprocessing focuses on prompt and schema context preparation,
2. feature selection is represented by schema relevance ranking,
3. model evaluation mixes generation quality checks with execution and safety outcomes,
4. accuracy/precision/recall/F1 are most directly applicable to the safety-classification subset in current tests.

## Appendix D: Reproducibility Guide

1. Configure backend environment variables (`GEMINI_API_KEY`, `SECRET_KEY`, `FERNET_KEY`, `REDIS_URL`).
2. Start Redis and backend service.
3. Start frontend service.
4. Register user account and add database connection.
5. Run backend test suite for verification.
6. Optionally run golden NL2SQL tests with Gemini key enabled.

---

**End of Report**
