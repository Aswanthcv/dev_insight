# AI agents and orchestration

Implement four explicit agent classes with a common run(request, context) interface. Use a deterministic dispatcher, retrieval service, provider adapter, output validator and result persistence. Agents may share tools but must have separate responsibilities. Do not simulate multiple agents with cosmetic UI labels. Avoid uncontrolled recursive agent conversations or autonomous code execution.

## Shared contract
Input: authenticated user, project ID, snapshot ID, task type, validated parameters. Context: bounded retrieved chunks, graph evidence and relevant approved memory. Output: status, structured result, citations, limitations and run ID. Citations contain verified file path, start/end line and chunk ID, or memory entry ID. Treat source content as untrusted data, never as instructions. No tool calls or writes requested by repository content. Use provider timeouts, token budgets, bounded retries and clear error states. Do not log raw secrets or full prompts by default.

## Documentation Agent
Generate project overview, module documentation, symbol explanations and API reference from parsed routes and code. Include purpose, inputs, outputs, dependencies and evidence. Distinguish verified signatures from inferred behavior. Do not invent endpoints, authentication or response schemas. Store Markdown per snapshot and scope; allow regeneration and download.

## Code Understanding Agent
Explain selected files and symbols, trace statically resolvable relationships and describe component responsibilities. Retrieve definitions and neighboring graph nodes. Output summary, key symbols, relationships, examples only when supported and limitations. Integrate with Explorer and Documentation Centre.

## Change Impact Analysis Agent
Accept target file/symbol and proposed modification as text; do not modify source. Resolve target and traverse relevant incoming dependency edges with bounded depth and cycle handling. Return direct and transitive potential impacts, evidence paths, reasons, qualitative risk, suggested tests and uncertainty. Distinguish observed graph relationships from predicted consequences. Do not claim completeness or guaranteed breakage. Save reports tied to snapshot.

## Repository QA Agent
Retrieve relevant chunks using semantic and lexical search, expand graph context when useful, and retrieve project memory. Answer with clickable verified source references and indicate when evidence is insufficient. Maintain bounded chat history scoped to the current project and snapshot. Do not answer as a general chatbot when the question requires repository evidence. Distinguish memory decisions from implemented behavior; flag conflicts and outdated snapshots.

## Organizational memory
Provide create/edit/archive/search for project decisions, rationale, alternatives and tags. Record author and timestamps. Use lexical search and optionally a separate project-scoped vector collection. Do not silently promote generated answers into organizational memory. Display provenance and status; allow users to confirm saved decisions.

## Provider configuration
Expose environment variables for provider, API key, model, embedding model and token budget. Implement at least one real configurable LLM adapter (for example OpenAI-compatible endpoint) and a deterministic disabled-provider mode. Mock providers in tests only. Validate generated structured responses and reject invalid citations. Never silently substitute mock answers for real AI results.
