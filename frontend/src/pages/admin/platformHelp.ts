import type { Platform } from '../../api/types';

export const PLATFORM_HELP: Record<Platform, { boardId: string; host?: string }> = {
  workday: {
    boardId: 'The tenant and site in the careers address, such as crowdstrike/crowdstrikecareers',
    host: 'Such as crowdstrike.wd5.myworkdayjobs.com',
  },
  greenhouse: { boardId: 'The company name in the job board address, such as anthropic' },
  ashby: { boardId: 'The company name in the job board address, such as anthropic' },
  lever: { boardId: 'The company name in the job board address, such as anthropic' },
  oracle: {
    boardId: 'The site number, such as CX_45001',
    host: 'Such as eeho.fa.us2.oraclecloud.com',
  },
  icims: { boardId: 'The short company name, such as amd', host: 'Such as careers.amd.com' },
  comeet: { boardId: 'The company name and number, such as silverfort/54.007' },
  successfactors: {
    boardId: 'The full careers site address, such as https://careers.example.com/',
  },
};
