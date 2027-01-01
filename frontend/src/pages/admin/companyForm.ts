import { PLATFORMS, type Company, type CompanyCreate } from '../../api/types';
import { PLATFORM_HELP } from './platformHelp';

export type CompanyFormValues = ReturnType<typeof readCompanyForm>;

export function readCompanyForm(company?: Company) {
  return {
    name: company?.name ?? '',
    platform: company?.platform ?? PLATFORMS[0],
    board_id: company?.board_id ?? '',
    host: company?.host ?? '',
    careers_url: company?.careers_url ?? '',
    home_zip: company?.home_zip ?? '',
    preset_ids: company?.preset_ids ?? [],
  };
}

export function buildCompanyBody(form: CompanyFormValues): CompanyCreate {
  return {
    ...form,
    host: PLATFORM_HELP[form.platform].host ? form.host : null,
    careers_url: form.careers_url || null,
    home_zip: form.home_zip.trim() || null,
  };
}
