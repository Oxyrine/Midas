# Midas

Midas calls a family's gold loan lenders, asks what each will allow, and reworks the cheapest way to
keep the family's gold after every answer. The AI hears and speaks; plain Python does every sum.

**Lenders are simulated and the family is made up. This is a demo, not financial advice.**

**Try it: https://midas-gold.onrender.com** (turn your sound on; the first visit can take a minute while the free server wakes)

Being built for the Sarvam Year-End Hackathon, 25 to 29 December 2026.

## Working so far

- The planner, the question picker and the session rules, checked against a second search on made-up families
- Turning a lender's Hindi, Tamil or English reply into facts, with a second model that can block a yes ([scores](docs/understanding.md))
- Conversation is in Tamil, Hindi and English only; written confirmation letters show Tamil beside English and offer additional Indian languages once saved
- The whole conversation through an API, by typing or with buttons: read-back, accepting amounts, one follow-up, undo, and playing a lender yourself
- The page: the call, the plan and every jewel's place side by side, on a laptop or a phone
- A Sarvam client that saves every answer, records what it cost and stops at a credit limit

Each Sarvam product has answered at least one real call. What we learned is in [docs/first-calls.md](docs/first-calls.md).

## Try it

Needs [uv](https://docs.astral.sh/uv/) and Node 24. No API key is needed: the demo's lines run on saved Sarvam answers.

```sh
uv sync
npm ci --prefix web
npm run build --prefix web
uv run uvicorn api.main:app --port 8000
```

Then open http://127.0.0.1:8000.

## Run the tests

Needs [uv](https://docs.astral.sh/uv/). No API key is needed.

```sh
uv sync
uv run pytest -q
uv run python -m tests.stress 1000 1
```
