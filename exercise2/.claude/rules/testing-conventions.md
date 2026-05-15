---
paths: ["**/*.test.*", "**/*.spec.*"]
---

# Testing Conventions

These rules apply automatically when editing any test file regardless of directory location.

## Framework & Setup

- Use **Jest** with `@testing-library/react` for component tests
- Use **MSW** (Mock Service Worker) for API mocking — never mock `fetch` or `axios` directly
- Test files live alongside source: `Button.tsx` → `Button.test.tsx`

## Test Structure

```typescript
describe('ComponentName', () => {
  // Happy path first
  it('renders correctly with required props', () => { ... });

  // Edge cases
  it('shows error state when data is null', () => { ... });

  // User interactions
  it('calls onSubmit with form values on submit', async () => { ... });
});
```

## Coverage Requirements

- API handlers: ≥ 80% branch coverage (enforced in CI)
- React components: ≥ 70% branch coverage
- Utility functions: 100% line coverage

## Mocking Patterns

```typescript
// Correct — MSW handler
server.use(
  http.get('/api/orders/:id', ({ params }) =>
    HttpResponse.json({ data: mockOrder })
  )
);

// Wrong — direct fetch mock
global.fetch = jest.fn().mockResolvedValue({ json: () => mockOrder });
```

## Assertions

- Prefer `screen.getByRole` over `getByTestId` (tests accessibility)
- Use `userEvent` over `fireEvent` for realistic user interactions
- Assert visible text and ARIA attributes, not implementation details
