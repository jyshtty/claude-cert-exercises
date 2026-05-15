# Code Review Checklist

Run the team's standard code review checklist against the current changes.

## Instructions

Review the staged/changed files and evaluate each category below. For each issue found, report:
- **File and line number**
- **Category** (from the list below)
- **Severity**: critical / warning / suggestion
- **Description** of the issue
- **Suggested fix**

## Review Categories

### 1. Correctness
- Logic errors or off-by-one bugs
- Incorrect error handling (swallowed exceptions, wrong status codes)
- Race conditions or incorrect async usage

### 2. Security
- Unvalidated user input reaching DB or shell commands
- Hardcoded secrets or credentials
- Missing auth checks on sensitive endpoints
- XSS or injection vulnerabilities

### 3. TypeScript / Type Safety
- Use of `any` without justification
- Missing null checks on optional fields
- Incorrect generic type usage

### 4. Test Coverage
- New code paths without corresponding tests
- Tests that only cover the happy path, missing edge cases
- Missing error path coverage for API handlers

### 5. API Conventions (for `src/api/**` files)
- Responses not following the standard envelope format
- Error handling not using `ApiError`
- Sequential awaits where `Promise.all` would be appropriate

### 6. Performance
- N+1 query patterns
- Missing pagination on list endpoints
- Synchronous operations that should be async

## Output Format

```
## Review Summary

### Critical Issues (must fix before merge)
...

### Warnings (should fix)
...

### Suggestions (optional improvements)
...

### Verdict
APPROVE / REQUEST_CHANGES — brief rationale
```

Only report issues that are clearly present in the changed code. Do not flag style preferences or speculative issues.
