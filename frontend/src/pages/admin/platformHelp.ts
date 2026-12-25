import type { Platform } from '../../api/types';

const COMPANY_IN_ADDRESS = 'The company name in the job board address, such as anthropic';
const CAREERS_ADDRESS = 'The full careers site address, such as https://careers.example.com/';
const OPTIONAL_HOST = 'Only when the company uses its own web address';
const ONE_COMPANY = 'Any short name, such as main. This platform is one company';

export const PLATFORM_HELP: Record<Platform, { boardId: string; host?: string }> = {
  workday: {
    boardId: 'The tenant and site in the careers address, such as crowdstrike/crowdstrikecareers',
    host: 'Such as crowdstrike.wd5.myworkdayjobs.com',
  },
  greenhouse: { boardId: COMPANY_IN_ADDRESS },
  ashby: { boardId: COMPANY_IN_ADDRESS },
  lever: { boardId: COMPANY_IN_ADDRESS },
  oracle: {
    boardId: 'The site number, such as CX_45001',
    host: 'Such as eeho.fa.us2.oraclecloud.com',
  },
  icims: { boardId: 'The short company name, such as amd', host: 'Such as careers.amd.com' },
  comeet: { boardId: 'The company name and number, such as silverfort/54.007' },
  successfactors: { boardId: CAREERS_ADDRESS },
  smartrecruiters: { boardId: COMPANY_IN_ADDRESS },
  workable: { boardId: COMPANY_IN_ADDRESS },
  bamboohr: { boardId: COMPANY_IN_ADDRESS },
  rippling: { boardId: COMPANY_IN_ADDRESS },
  jazzhr: { boardId: COMPANY_IN_ADDRESS },
  jobvite: { boardId: COMPANY_IN_ADDRESS },
  ukg: {
    boardId:
      'The company code and board number, such as HOO1006HEECI/d2bd89ae-5c9c-494f-9f12-45e36d897985',
    host: 'Such as recruiting2.ultipro.com',
  },
  phenom: { boardId: 'The region and language, such as us/en', host: 'Such as careers.pnc.com' },
  eightfold: {
    boardId: 'The company web domain, such as microsoft.com',
    host: 'Such as apply.careers.microsoft.com',
  },
  legacyicims: {
    boardId: 'The short company name, such as schwab',
    host: 'Such as career-schwab.icims.com',
  },
  avature: { boardId: CAREERS_ADDRESS },
  taleo: { boardId: 'The company name and section, such as valero/2' },
  sitemap: { boardId: CAREERS_ADDRESS },
  dayforce: {
    boardId: 'The company and portal name, such as esentire/CANDIDATEPORTAL',
    host: 'Such as jobs.dayforcehcm.com',
  },
  adpcx: { boardId: 'The site name in the address myjobs.adp.com/name, such as fanuc' },
  adp: { boardId: 'The cid number in the job board address' },
  paylocity: { boardId: 'The long company number in the job board address' },
  gem: { boardId: COMPANY_IN_ADDRESS },
  applicantpro: { boardId: COMPANY_IN_ADDRESS },
  brassring: { boardId: 'The partner and site numbers, such as 25771_5403', host: OPTIONAL_HOST },
  jibe: { boardId: 'The short company name, such as garmin', host: 'Such as careers.garmin.com' },
  paycom: { boardId: 'The long company key in the job board address', host: OPTIONAL_HOST },
  taleobe: {
    boardId: 'The company and site number, such as OLIN/47',
    host: 'Such as phe.tbe.taleo.net/phe02',
  },
  recruitee: { boardId: COMPANY_IN_ADDRESS },
  breezy: { boardId: COMPANY_IN_ADDRESS },
  pinpoint: { boardId: COMPANY_IN_ADDRESS, host: OPTIONAL_HOST },
  hrmdirect: { boardId: COMPANY_IN_ADDRESS },
  metacareers: { boardId: ONE_COMPANY },
  google: { boardId: ONE_COMPANY },
  apple: { boardId: ONE_COMPANY },
  amazon: { boardId: ONE_COMPANY },
  walmart: { boardId: ONE_COMPANY },
};
