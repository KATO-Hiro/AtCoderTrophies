# AGENTS.md

AtCoderTrophies — A web application that generates SVG trophy badges based on AtCoder competitive programming statistics.

## Tech Stack

- **Frontend**: Next.js (Node 26, pnpm) — deployed on Vercel
- **Backend**: FastAPI (Python 3.12, uv) — deployed on Vercel Serverless
- **Version management**: mise (`.tool-versions`)

## Planning

After implementation, keep the plan focused on what the code doesn’t show: decisions and their rationale, verification results, and remaining tasks.

## Commits

Commit incrementally, with each commit covering one meaningful, self-contained change.

## Commands

### Backend (`cd backend`)

```bash
make install    # Install dependencies via uv
make dev        # Run dev server at localhost:8000
make fmt        # Format with ruff
make lint       # Lint with ruff (auto-fix)
make check      # Type check with ty
make test       # Run pytest with VCR cassettes
make coverage   # Run tests with coverage report
```

### Frontend (`cd frontend`)

```bash
pnpm install    # Install dependencies
pnpm dev        # Dev server at localhost:3000
pnpm build      # Production build
pnpm lint       # Vite+ formatting and lint check
pnpm lint:fix   # Format and apply safe lint fixes
pnpm format     # Oxfmt through Vite+
pnpm check      # CI formatting and lint checks
pnpm test       # Run frontend unit tests with Vite+
```

### Single backend test

```bash
cd backend && uv run pytest tests/test_main.py::test_function_name -v
```
