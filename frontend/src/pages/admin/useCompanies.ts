import {
  keepPreviousData,
  useIsMutating,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query';
import { request } from '../../api/client';
import type {
  Company,
  CompanyCreate,
  CompanyPage,
  CompanyQuery,
  CompanyTestResponse,
  CompanyUpdate,
  PresetCompaniesChange,
} from '../../api/types';
import { PRESETS_KEY } from '../profile/useProfile';

const COMPANIES_PATH = '/admin/companies';
const COMPANIES_KEY = 'companies';
const CHANGE_COMPANIES_KEY = ['change-companies'];

export function useCompanies(query: CompanyQuery) {
  return useQuery({
    queryKey: [COMPANIES_KEY, query],
    queryFn: ({ signal }) => request<CompanyPage>(COMPANIES_PATH, { query, signal }),
    placeholderData: keepPreviousData,
  });
}

// The warning before a preset's list empties reads its company count, so the next change waits
// until the last one has refreshed that count.
export function useIsCompanyChanging(): boolean {
  return useIsMutating({ mutationKey: CHANGE_COMPANIES_KEY }) > 0;
}

export function useSaveCompany(id?: number) {
  const refresh = useRefreshCompanies();
  return useMutation({
    mutationKey: CHANGE_COMPANIES_KEY,
    mutationFn: (body: CompanyCreate) =>
      id === undefined
        ? request<Company>(COMPANIES_PATH, { method: 'POST', body })
        : request<Company>(`${COMPANIES_PATH}/${id}`, { method: 'PATCH', body }),
    onSuccess: refresh,
  });
}

export function useUpdateCompany(id: number) {
  const refresh = useRefreshCompanies();
  return useMutation({
    mutationKey: CHANGE_COMPANIES_KEY,
    mutationFn: (body: CompanyUpdate) =>
      request<Company>(`${COMPANIES_PATH}/${id}`, { method: 'PATCH', body }),
    onSuccess: refresh,
  });
}

export function useChangePresetCompanies(presetId: number) {
  const refresh = useRefreshCompanies();
  return useMutation({
    mutationKey: CHANGE_COMPANIES_KEY,
    mutationFn: (body: PresetCompaniesChange) =>
      request<void>(`/admin/presets/${presetId}/companies`, { method: 'POST', body }),
    onSuccess: refresh,
  });
}

export function useTestCompany(id: number) {
  return useMutation({
    mutationFn: () =>
      request<CompanyTestResponse>(`${COMPANIES_PATH}/${id}/test`, { method: 'POST' }),
  });
}

function useRefreshCompanies() {
  const client = useQueryClient();
  // Each preset carries a count of its companies.
  return () =>
    Promise.all([
      client.invalidateQueries({ queryKey: [COMPANIES_KEY] }),
      client.invalidateQueries({ queryKey: PRESETS_KEY }),
    ]);
}
