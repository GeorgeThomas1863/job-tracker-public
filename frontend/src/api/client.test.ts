import { ApiError, request } from './client';
import { fakeApi } from '../test/fakeApi';

test('sends cookies and serializes queries without dropping false or zero', async () => {
  const fetch = fakeApi([
    { path: '/api/jobs?search=a+%26+b&show_closed=false&min_score=0', body: { total: 1 } },
  ]);
  await expect(
    request('/jobs', {
      query: { search: 'a & b', show_closed: false, min_score: 0, page: undefined },
    }),
  ).resolves.toEqual({ total: 1 });
  expect(fetch).toHaveBeenCalledWith(
    expect.any(String),
    expect.objectContaining({ credentials: 'include' }),
  );
});

test('sends JSON and accepts empty success replies', async () => {
  const fetch = fakeApi([{ path: '/api/auth/logout', method: 'POST', status: 204 }]);
  await expect(
    request<void>('/auth/logout', { method: 'POST', body: { token: 'test' } }),
  ).resolves.toBeUndefined();
  expect(fetch).toHaveBeenCalledWith(
    '/api/auth/logout',
    expect.objectContaining({ body: '{"token":"test"}' }),
  );
});

test.each([401, 403, 404, 409, 422, 429, 500])(
  'preserves status %s and readable API detail',
  async (status) => {
    fakeApi([{ path: '/api/jobs', status, body: { detail: 'Request refused' } }]);
    await expect(request('/jobs')).rejects.toMatchObject({ status, detail: 'Request refused' });
  },
);

test('reports non-JSON failures as ApiError', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('Bad gateway', { status: 502 })));
  await expect(request('/jobs')).rejects.toBeInstanceOf(ApiError);
});

test('adds request context to network errors', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')));
  await expect(request('/jobs')).rejects.toThrow('GET /api/jobs');
});
