# Workspace

## Overview

pnpm workspace monorepo using TypeScript. Each package manages its own dependencies.

## Stack

- **Monorepo tool**: pnpm workspaces
- **Node.js version**: 24
- **Package manager**: pnpm
- **TypeScript version**: 5.9
- **API framework**: Express 5
- **Database**: PostgreSQL + Drizzle ORM
- **Validation**: Zod (`zod/v4`), `drizzle-zod`
- **API codegen**: Orval (from OpenAPI spec)
- **Build**: esbuild (CJS bundle)

## Key Commands

- `pnpm run typecheck` — full typecheck across all packages
- `pnpm run build` — typecheck + build all packages
- `pnpm --filter @workspace/api-spec run codegen` — regenerate API hooks and Zod schemas from OpenAPI spec
- `pnpm --filter @workspace/db run push` — push DB schema changes (dev only)
- `pnpm --filter @workspace/api-server run dev` — run API server locally

See the `pnpm-workspace` skill for workspace structure, TypeScript setup, and package details.

## Telegram Translator Bot

A Python Telegram bot located in `telegram-bot/`.

### Stack
- **aiogram** — async Telegram bot framework
- **deep-translator** — Google Translate integration
- **langdetect** — automatic language detection
- **Flask** — keep-alive server for 24/7 uptime (port 9000)

### Files
- `telegram-bot/bot.py` — main bot logic
- `telegram-bot/keep_alive.py` — Flask keep-alive server
- `telegram-bot/languages.py` — supported languages & flags

### Features
- Auto-detects language and translates to/from Uzbek
- Preset modes: Uzbek↔English, Russian→Uzbek, German→Uzbek, Korean→Uzbek
- Custom source/target language pair selection
- FSM-based conversation flow for custom mode picker
- 24/7 keep-alive via Flask on port 9000

### Secrets
- `TELEGRAM_BOT_TOKEN` — bot token from BotFather

### Workflow
- Name: `Telegram Bot`
- Command: `python telegram-bot/bot.py`
