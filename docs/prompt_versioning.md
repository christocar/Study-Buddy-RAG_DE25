# Prompt versioning

The instructions for the answer step live in two places:

| Where | What |
|---|---|
| `src/study_buddy/qa/prompts.py` | `GENERATION_INSTRUCTIONS`, the source of truth. Always used without Logfire. |
| Logfire, managed variable `generation_instructions` | A copy that can be changed without a redeploy. |

`generation.py` asks Logfire for the variable. If there is no key, if Logfire cannot be
reached, or if no label serves traffic, the app uses the text in the repo. The app never
breaks because of Logfire.

## What the app needs to read from Logfire

1. `logfire.configure()` must run when the app starts (comes with #59). Without it,
   Logfire never reads `LOGFIRE_API_KEY` and the repo text is always used.
2. `LOGFIRE_API_KEY` in `.env`. This is **not** the same as `LOGFIRE_TOKEN`:

| Variable | Does |
|---|---|
| `LOGFIRE_TOKEN` | Sends traces to Logfire (write) |
| `LOGFIRE_API_KEY` | Reads managed variables (scope `project:read_variables`) |

## Set it up in your own Logfire project (free plan)

1. Open your project, then **Managed variables** → **New variable**.
   - Type: `Text (string)`
   - Name: `generation_instructions`
   - External: off
2. Click **Edit** and paste the text of `GENERATION_INSTRUCTIONS` from `prompts.py`. Save.
3. **Add label** → `production`, pointing at the version you just saved.
4. **Targeting** tab → `production` 100 %, `latest` 0 % → **Publish changes**.
5. Click **Create API key** on the variable page. Check that the project is right and that
   the scope is `project:read_variables` (not `read_external_variables`).
   Put it in `.env` as `LOGFIRE_API_KEY=...`.

## Change the prompt

1. Change `GENERATION_INSTRUCTIONS` in `prompts.py` and bump `GENERATION_PROMPT_VERSION`.
2. Save the same text as a new version in Logfire.
3. Move the `production` label to the new version. Saving a version alone changes nothing.

Logfire numbers its versions itself (1, 2, 3 ...), so the repo version and the Logfire
version do not have to match. The span `generate answer` logs both:
`repo_prompt_version` and `logfire_prompt_version`, plus `prompt_source`
(`resolved` = from Logfire, `code_default` = from the repo).

## Pitfalls we hit

| Symptom | Cause |
|---|---|
| Logfire refuses the name `prompt__generation` | The `prompt__` prefix is reserved for Prompt Management, which needs the gateway. Use a plain variable. |
| Always `code_default`, no error | `logfire.configure()` has not run, or no label gets traffic in Targeting. |
| The key works but sees no variables | The key belongs to another project, or has the scope `read_external_variables`. |