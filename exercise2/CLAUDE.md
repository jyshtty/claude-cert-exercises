# Project Standards

This project uses TypeScript (strict mode) for the API layer and React (functional components with hooks) for the UI layer. All contributors must follow the conventions below.

## Universal Standards

- TypeScript strict mode is enabled — no implicit `any`, no `ts-ignore` without justification
- All async operations use `async/await` (no raw `.then()` chains)
- Functions must have explicit return types
- Use named exports over default exports
- Commits follow Conventional Commits format (`feat:`, `fix:`, `chore:` etc.)

## Testing

- All new features require unit tests
- Tests live alongside source files (`Button.tsx` → `Button.test.tsx`)
- Minimum 80% branch coverage for API handlers
- See path-specific rules for Jest conventions loaded automatically when editing test files

## Area-Specific Conventions

Path-specific rules are loaded automatically based on the file you are editing:

- **API handlers** (`src/api/**`): structured error responses, async/await patterns → loaded from `.claude/rules/api-conventions.md`
- **Test files** (`**/*.test.*`): Jest setup, mock patterns, coverage thresholds → loaded from `.claude/rules/testing-conventions.md`
- **Infrastructure** (`terraform/**`): naming conventions, module structure → loaded from `.claude/rules/terraform.md`

## Available Skills

- `/codebase-analysis [area]` — runs isolated codebase exploration without polluting your main session
- `/review` — runs the standard PR review checklist against staged changes
