# API key

Our Azure URL is public, so anyone could spam `/ask` on our credits. Now every endpoint except `/health` asks for a key in the header `X-API-Key`.

```text
Streamlit (api_client.py) ── X-API-Key ──► FastAPI (require_api_key)
                                             ├─ right key   → 200, the endpoint runs
                                             └─ no or wrong → 401
```

## Locked or open?

The backend decides, from `API_KEY` in its environment:

| `API_KEY` | Where           | What happens                                         |
| --------- | --------------- | ---------------------------------------------------- |
| set       | Azure           | no key or a wrong key gives **401**                  |
| empty     | our laptops, CI | the check is **off**, and the log says so at startup |

Like a front door: lock it when you're out (Azure), no need when you're home alone (localhost).

`/health` is always open, so Docker and Azure can check that the app is up.

## How it's built

**Backend:**

- `api/auth.py`: `require_api_key()` reads `API_KEY` with `os.getenv` and compares it with the header. No key set: it just returns.
- `api/main.py`: the check goes on four routers with `dependencies=[Depends(require_api_key)]`. One place, no endpoint file changed.

**Frontend:**

- `frontend/config.py`: pydantic-settings reads `API_URL` and `API_KEY` when the page starts. A URL without `http://`, or a key under 32 characters, stops the start with a clear error.
- `api_client.py`: sends `X-API-Key` on every call when there is a key.

**The rest:**

- `docker-compose.yml`: the backend gets `API_KEY` from `.env`, and the frontend gets the same value.
- `evals/abstention_injection.py`: sends the key too, so Aira's eval still works.
- `tests/conftest.py`: every test starts with the check off, so `--env-file .env` with a key still passes.

## Try it

1. Make a key and put it in `.env`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
# API_KEY=<the key>
```

2. `docker compose up -d --build`
3. The app works as before, because the frontend sends the key.
4. Without the frontend:

```bash
curl -i localhost:8000/documents                        # 401
curl -i localhost:8000/documents -H "X-API-Key: <key>"  # 200
curl -i localhost:8000/health                           # 200, always open
```

To turn it off again, empty `API_KEY=` and run `docker compose up -d --force-recreate`.

## For the deploy (#91)

- Set `API_KEY` as a secret on **both** the backend and the frontend in Azure, with the same value.
- After the deploy, check the backend log. If it says the key check is off, the secret is missing.
