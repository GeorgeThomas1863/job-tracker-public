import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { request } from '../../api/client';
import type {
  Company,
  CompanyCreate,
  CompanyPage,
  CompanyQuery,
  CompanyTestResponse,
  CompanyUpdate,
} from '../../api/types';

const COMPANIES_PATH = '/admin/companies';
const COMPANIES_KEY = 'companies';

export function useCompanies(query: CompanyQuery) {
  return useQuery({
    queryKey: [COMPANIES_KEY, query],
    queryFn: ({ signal }) => request<CompanyPage>(COMPANIES_PATH, { query, signal }),
    placeholderData: keepPreviousData,
  });
}

export function useSaveCompany(id?: number) {
  const refresh = useRefreshCompanies();
  return useMutation({
    mutationFn: (body: CompanyCreate) =>
      id === undefined
        ? request<Company>(COMPANIES_PATH, { method: 'POST', body })
        : request<Company>(`${COMPANIES_PATH}/${id}`, { method: 'PATCH', body }),
    onSuccess: refresh,
  });
}

export function useSetCompanyActive(id: number) {
  const refresh = useRefreshCompanies();
  return useMutation({
    mutationFn: (body: CompanyUpdate) =>
      request<Company>(`${COMPANIES_PATH}/${id}`, { method: 'PATCH', body }),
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
  return () => client.invalidateQueries({ queryKey: [COMPANIES_KEY] });
}
