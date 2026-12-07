## Why

The local stack moves to newer DIAL Core, Chat and chat themes images. The local-stack spec names
every pinned image tag, so each bump has to edit the spec too, and a bump that does not leaves the
spec wrong. `docker-compose.yml` is the one place that owns the tags.

## What Changes

- Bump the `epam/ai-dial-core`, `epam/ai-dial-chat` and `epam/ai-dial-chat-themes` images in
  `docker-compose.yml`. `epam/ai-dial-adapter-dial` and `redis` keep their tags.
- The local-stack spec keeps the rule that every upstream image has a concrete tag, and that the
  themes tag is built for the pinned chat's line, but it names no tag.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `local-stack`: the requirements "Pinned infrastructure images" and "DIAL adapter routes LLM
  calls to the upstream provider" no longer name an image tag.

## Impact

- `docker-compose.yml`: three image tags.
- `openspec/specs/local-stack/spec.md`: updated through this change's delta.
- No application code, README or `.env.example` change.
