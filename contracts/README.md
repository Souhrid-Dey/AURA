# A.U.R.A Wire Protocol Contracts

Canonical JSON Schema (Draft 2020-12) definitions shared between:
- **Backend (`backend/src/aura_core/api/schemas.py`)**: FastAPI Pydantic v2 models
- **Client (`client/lib/core/models/protocol.dart`)**: Flutter/Dart DTOs

## Schemas
- [ws_protocol.schema.json](./ws_protocol.schema.json): WebSocket `ChatRequest`, `CancelRequest`, and `StreamEvent` union (`meta`, `thinking_delta`, `content_delta`, `sentence_ready`, `done`, `error`).
- [rest_api.schema.json](./rest_api.schema.json): REST `/health`, `/api/v1/status`, `/api/v1/sessions*`, `/api/v1/memories*`, `/api/v1/notes/save`, and `/api/v1/rag/reindex` payloads.

Any wire schema change requires updating both Pydantic models and Dart DTOs and passing `pytest tests/contracts/test_contracts.py -v`.
