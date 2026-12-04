# SkillBridge Architecture

> Draft outline. Fill in as the system is built.

## System overview

```mermaid
flowchart LR
    UI[React frontend<br/>Applicant / Recruiter] -->|REST /api| API[FastAPI]
    API --> P[Parsing<br/>PDF / DOCX / TXT]
    API --> S[Services<br/>extraction · matching · roadmap · ranking · graph]
    S --> G[LLM Gateway]
    G -->|HTTPS| LLM[(gemma4:26b<br/>Ollama)]
    S --> F[Rule-based fallback]
```

## LLM flow (resilience)

1. Build the prompt (user content wrapped as data, never as instructions)
2. Call `gemma4:26b` with a JSON schema (`format`), `temperature: 0`, timeout
3. Validate the response against the Pydantic schema
4. On invalid output: repair, then retry with backoff
5. After the last failure: rule-based fallback, response marked `degraded`

## Design decisions

- The LLM extracts facts; scores and comparisons are calculated in code.
- TODO

## Failure cases handled

| Case | Handling |
|---|---|
| TODO | TODO |
