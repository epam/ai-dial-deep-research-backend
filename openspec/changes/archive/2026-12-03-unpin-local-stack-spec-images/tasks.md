## 1. Compose

- [x] 1.1 In `docker-compose.yml`, bump the `epam/ai-dial-core`, `epam/ai-dial-chat` and `epam/ai-dial-chat-themes` tags, and keep the `epam/ai-dial-adapter-dial` and `redis` tags

## 2. Verification

- [x] 2.1 `openspec validate unpin-local-stack-spec-images --strict` passes
- [x] 2.2 After the delta is synced, no live spec under `openspec/specs/` names an image tag
