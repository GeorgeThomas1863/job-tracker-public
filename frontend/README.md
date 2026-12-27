# Frontend foundation

Run `npm ci`, `npm run check`, and `npm run build` from this directory. Use Node 22.12 or newer. `npm run dev` uses `FRONTEND_PORT` and fails if it is occupied. `/api` goes to `BACKEND_PORT` on localhost; set the process environment variable `API_PROXY_TARGET` to change the whole target. `vite.config.ts` takes only these two ports from the project's `.env` (or the file in `APP_ENV_FILE`); nothing from that file reaches the browser code. Both ports are required: `dev`, `build` and the tests in `check` stop with an error if either is missing. The proxy preserves the browser's Origin header.

`check` checks types, lints, and runs only `src/**/*.test.ts` and `src/**/*.test.tsx`. Browser tests belong in `e2e/` and run separately with `npm run e2e`. The browser script succeeds when no browser tests exist. Install the Playwright browser before adding browser tests.

## Page ownership

- Account and profile worker: replace files under `src/pages/auth/`, `src/pages/profile/`, and `src/pages/account/`. Each page has a default export.
- Jobs and admin worker: replace files under `src/pages/jobs/` and `src/pages/admin/`. Each page has a default export.
- Routes, shared components, session code, API types, and styles already exist. Both workers can import them without changing shared files.

## Shared APIs

Import each component from its own file in `src/components`. A question mark marks an optional prop.

| Component      | Props                                                                                                             |
| -------------- | ----------------------------------------------------------------------------------------------------------------- |
| AppLayout      | None; renders the route outlet, navigation, account menu, and verification banner                                 |
| Button         | Native button props; `variant?: 'primary' \| 'secondary' \| 'danger'`, `busy?: boolean`; default type is button   |
| TextField      | Native input props; `label: string`, `hint?: string`                                                              |
| TextArea       | Native textarea props; `label: string`, `hint?: string`                                                           |
| SelectField    | Native select props; `label`, `hint?`, `options: readonly { value: string; label: string }[]`                     |
| Checkbox       | Native input props except type; `label`, `hint?`                                                                  |
| TagInput       | `label`, `hint?`, `value: readonly string[]`, `onChange(value: string[])`                                         |
| FormError      | `error?: string \| Error \| null`, `id?: string`                                                                  |
| Notice         | `children: ReactNode`, `tone?: 'info' \| 'success' \| 'warning' \| 'error'`                                       |
| Dialog         | `open: boolean`, `title: string`, `onClose()`, `children: ReactNode`, `className?: string`                        |
| SidePanel      | Dialog props except className; uses the same focus management                                                     |
| Spinner        | `label?: string`                                                                                                  |
| EmptyState     | `title: string`, `description?: string`, `action?: ReactNode`                                                     |
| Pagination     | `data: Page<unknown>` (a list reply), `onPageChange(page: number)`                                                |
| SortableHeader | `label: string`, `field: T`, `sort: T`, `direction: 'asc' \| 'desc'`, `onSort(field: T, direction)`; renders a th |
| StatusBadge    | `status: JobStatus \| RunStatus \| BoardStatus \| null`                                                           |
| ScoreBadge     | `score: number \| null`                                                                                           |
| AccountMenu    | `user: User`; used by AppLayout                                                                                   |

`useCurrentUser()` returns the TanStack Query result containing `User | null`. Only a 401 means logged out; other errors remain visible. `CURRENT_USER_QUERY_KEY` is shared: after login or signup, set its data to the returned user. After profile confirmation or email verification, invalidate that query. Logout clears cached private data. The route guards render an outlet; profile and account routes need login, job and admin routes also need a confirmed profile, and admin routes also need admin access. Verification and password reset links are public so an emailed link works with an existing session.

`request<T>(path, { method?, query?, body?, signal? })` accepts paths such as `/jobs`, adds `/api`, includes cookies, and returns typed JSON. Pass a `FormData` body for resume drafting; other bodies are encoded as JSON. A 204 returns undefined. HTTP failures throw `ApiError` with `status` and `detail`. Cancellation preserves AbortError. Contract shapes and shared values live in `src/api/types.ts`; display labels live in `src/api/labels.ts`.

Use `.table-scroll` on a focusable container with an accessible label for horizontally scrolling tables. Alternatively use `className="responsive"` on a table and `data-label` on each body cell to stack rows on a phone. Preserve native table roles when changing display rules. Base styles and system light/dark tokens load once in `main.tsx`; page-specific styles belong in CSS modules.

## Reusable test tools

`renderApp(element, { route?, queryClient? })` from `src/test/render.tsx` returns the normal Testing Library render result, a user-event instance, and an isolated query client with retries disabled. It supplies MemoryRouter and QueryClientProvider. Test data builders such as `makeUser` and `makeJob` live in `src/test/builders.ts`.

`fakeApi([{ path: '/api/auth/me', method?: 'GET', status?: 200, body: user }])` from `src/test/fakeApi.ts` replaces fetch and returns its spy. Paths include the exact query string; defaults are GET and 200. A status of 204 has no body. Unexpected requests fail with method and path. Cleanup restores fetch after every test.
