## MODIFIED Requirements

### Requirement: DIAL adapter routes LLM calls to the upstream provider
The compose stack SHALL run an `ai-dial-adapter-dial` service (image `epam/ai-dial-adapter-dial`) that exposes the OpenAI-compatible chat-completion endpoint at `http://ai-dial-adapter-dial:5000/openai/deployments/<model>/chat/completions` on the docker network and forwards each call to the configured upstream LLM provider declared in `dial_conf/core/config.json`'s `models.<model>.upstreams` block. The adapter SHALL connect back to DIAL core via `DIAL_URL=http://core:8080` so it can resolve per-request configuration.

#### Scenario: Model endpoint resolves on the docker network
- **WHEN** DIAL core proxies a chat-completion request whose target model declares an `endpoint` of `http://ai-dial-adapter-dial:5000/openai/deployments/<model>/chat/completions`
- **THEN** the request SHALL reach the `ai-dial-adapter-dial` service via docker DNS, the adapter SHALL forward it to the configured upstream, and the response SHALL stream back through the same path

#### Scenario: Adapter not exposed on host
- **WHEN** the stack is up
- **THEN** the adapter SHALL be reachable only on the docker network (no host port mapping); host code (the dial-deep-research app) MUST go through DIAL core at `http://localhost:8081` rather than the adapter directly

### Requirement: Pinned infrastructure images
The compose file SHALL pin a concrete image tag (not `latest`) for each upstream service: DIAL core, the chat UI, themes, redis and the DIAL adapter. The compose file is the one place that names these tags. The themes tag SHALL be one built for the pinned chat's line, because a themes configuration built for another chat line loads without an error and applies almost nothing.

#### Scenario: Reproducible stack
- **WHEN** two contributors run `make infra-up` on different machines at different times without pulling new tags
- **THEN** they SHALL run the same upstream DIAL image versions
