---
context: fork
allowed-tools: Read, Grep, Glob
argument-hint: "<area-to-analyze e.g. 'src/api/orders' or 'authentication flow'>"
---

# Codebase Analysis

Performs an isolated, read-only exploration of a specific area of the codebase and returns a structured summary. Runs in a forked sub-agent context so the verbose discovery output does not pollute your main conversation.

## What This Skill Does

1. Locates all relevant files in the specified area using Glob and Grep
2. Reads entry points, key modules, and data flow paths
3. Identifies dependencies, patterns, and potential issues
4. Returns a concise structured summary with file paths and key findings

## Output Format

```
## Area: <area-name>

### Key Files
- path/to/file.ts — purpose and responsibility

### Data Flow
Brief description of how data moves through this area

### Patterns Used
- Pattern name: where and how it's applied

### Potential Issues
- Any notable concerns found during exploration

### Suggested Entry Points for Changes
- path/to/file.ts:42 — reason this is a good starting point
```

## Usage

```
/codebase-analysis src/api/orders
/codebase-analysis authentication flow
/codebase-analysis how refunds are processed
```
