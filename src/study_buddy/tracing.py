"""
Tracing: the one place where Logfire is set up.

Who calls it: api/main.py, once, when the app starts. Later the upload side
can call it too (ticket #59).

With a LOGFIRE_TOKEN in the environment, every question is sent to your own
Logfire project as one trace. Without a token nothing is sent and the app
works exactly as before, so CI and teammates without a token are fine.

The token is never written in the code. Logfire reads LOGFIRE_TOKEN from the
environment by itself.
"""

import logfire


def setup_tracing() -> None:
    """Turn Logfire on, and point it at the pydantic-ai agents."""
    # 1. The camera. "if-token-present" is the light switch: no token, no sending.
    #    console=False keeps the terminal and docker compose logs clean (D3).
    logfire.configure(
        send_to_logfire="if-token-present",
        service_name="study-buddy",
        console=False,
    )

    # 2. Record everything the agents do: the run, the model call, the tokens.
    #    Always AFTER configure(), or Logfire warns.
    logfire.instrument_pydantic_ai()
