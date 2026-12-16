Review the Clarivo application architecture and ensure that business logic is independent of the external Gemini API.

Requirements:
1. Keep all Gemini API calls inside the LLM provider layer.
2. PostgreSQL connection, schema inspection, SQL validation, and SQL execution must not depend on Gemini.
3. Create unit tests using mocked LLM responses so tests do not require a real Gemini API call.
4. Keep real Gemini integration tests separate and mark them with `@pytest.mark.integration`.
5. Implement graceful error handling when Gemini is unavailable, times out, or exceeds its API quota.
6. Do not skip or delete existing tests.
7. Do not replace real integration tests with mocked tests.
8. Preserve the existing project architecture and functionality wherever possible.

First inspect the existing code and tests. Identify dependencies between business logic and Gemini, then implement the necessary changes.

Run the test suite and report:
- Tests passing
- Tests failing
- Tests requiring a live Gemini API
- Any remaining dependencies on Gemini