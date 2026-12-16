# Phase 4: LLM Integration for Clarivo

Implement Phase 4 of the Clarivo Text-to-SQL project.

## Objective

Build a provider-independent LLM integration layer with Google Gemini as the first real provider.

The implementation must be modular, testable, and ready for future LLM providers.

IMPORTANT: Follow the existing project architecture. Inspect the existing files before creating or modifying anything. Do not rewrite working Phase 1–3 implementations.

## 1. Provider Interface (4.1)

Create a common abstract provider interface.

Requirements:
- Define a common generate_structured_output() method.
- Accept a system prompt, user prompt, expected Pydantic model and relevant generation configuration.
- Return validated Pydantic objects.
- Define consistent exception handling.
- Keep provider-specific code outside the interface.

Prepare the architecture for future OpenAI or other provider implementations.

## 2. Pydantic Response Models

Create reusable Pydantic models for structured LLM responses.

For the current phase, implement a schema suitable for Text-to-SQL generation.

Suggested fields:

- intent: string
- sql: optional string
- explanation: string
- confidence: float between 0 and 1

Add validation rules:
- Reject invalid confidence values.
- Reject malformed structured responses.
- Do not silently accept missing required fields.
- Do not execute generated SQL in this phase.

Keep the model extensible for later phases.

## 3. Gemini Implementation (4.2)

Implement Google Gemini using the official Google Gen AI SDK.

Requirements:
- Read GEMINI_API_KEY from environment variables.
- Never hardcode API keys.
- Use structured JSON output with a supported JSON response schema.
- Validate the result using the expected Pydantic model.
- Configure model name through environment variables.
- Support configurable request timeout.
- Implement bounded retries with exponential backoff for transient errors.
- Do not retry permanent errors such as invalid credentials or invalid configuration.
- Handle rate limits, network errors, timeouts and malformed responses.
- Avoid logging secrets or full sensitive prompts.

Use the current supported Google Gen AI SDK and API patterns. Do not use deprecated SDKs.

## 4. Configuration

Add or update .env.example with:

GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=your_supported_gemini_model
LLM_TIMEOUT_SECONDS=30
LLM_MAX_RETRIES=3

Ensure actual .env files remain excluded from Git.

## 5. Provider Factory

Create a provider factory that selects the configured provider.

Example:

LLM_PROVIDER=gemini

The factory should return the Gemini provider when configured.

Raise a clear configuration error for unsupported providers.

## 6. Mocked Tests (4.3)

Write tests using pytest and mocked Gemini API calls.

Test:
- Successful structured response.
- Pydantic validation failure.
- API timeout.
- Network failure.
- Rate limiting.
- Retry behavior.
- Maximum retry limit.
- Invalid API key.
- Provider factory behavior.

Mock external Gemini API calls. Automated tests must not consume real API credits.

## 7. Real Integration Test

Provide a separate integration test that:

1. Loads GEMINI_API_KEY from the environment.
2. Sends one real request to Gemini.
3. Requests a structured response.
4. Validates the response against the Pydantic model.
5. Prints the validated result.

Do not run this test automatically as part of the normal unit test suite.

The real integration test must be explicitly triggered.

## 8. Completion Criteria

Phase 4 is complete only when:

- Provider interface is implemented.
- Gemini provider works.
- Structured output is validated through Pydantic.
- Timeout and retry mechanisms work.
- Mocked tests pass.
- One real Gemini API call successfully returns a valid Pydantic object.

Do not implement SQL execution, query generation endpoints, database modification or later phases.

At completion, report:
- Files created and modified.
- Dependencies added.
- Environment variables required.
- Mocked test results.
- Real Gemini integration test result.
- Any unresolved issues.