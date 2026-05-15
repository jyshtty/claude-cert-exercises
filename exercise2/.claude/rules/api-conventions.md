---
paths: ["src/api/**/*"]
---

# API Handler Conventions

These rules apply automatically when editing files under `src/api/`.

## Response Format

All API handlers must return responses in the standard envelope:

```typescript
// Success
{ data: T; meta?: { page?: number; total?: number } }

// Error
{ error: { code: string; message: string; details?: unknown } }
```

## Error Handling

Always use the typed `ApiError` class — never `throw new Error(string)` in handlers:

```typescript
import { ApiError } from '@/lib/errors';

// Correct
throw new ApiError('ORDER_NOT_FOUND', 'Order ORD-123 does not exist', 404);

// Wrong
throw new Error('not found');
```

## Async Patterns

- Wrap all handler bodies in try/catch; let the global error middleware handle uncaught cases
- Use `Promise.all()` for independent parallel operations; do not await sequentially
- Set explicit timeouts on external service calls (default: 5000ms)

```typescript
// Correct — parallel
const [customer, order] = await Promise.all([
  getCustomer(customerId),
  getOrder(orderId),
]);

// Wrong — sequential when independent
const customer = await getCustomer(customerId);
const order = await getOrder(orderId);
```

## Validation

Use Zod schemas at the handler boundary. Validate request body and query params before any business logic.

```typescript
const schema = z.object({ orderId: z.string().regex(/^ORD-\d+$/) });
const { orderId } = schema.parse(req.body);
```
