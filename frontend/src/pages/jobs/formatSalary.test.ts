import { formatSalary } from './formatSalary';

// Salaries as the job boards write them.
test.each([
  ['$211K - $234K', '$211K – $234K'],
  ['US Salary Range: $165,000 - $218,000 USD', '$165K – $218K'],
  ['74,200.00 - 129,800.00 USD annually', '$74K – $130K'],
  ['$125,000 to $155,000', '$125K – $155K'],
  ['$127K - $166.5K', '$127K – $167K'],
  ['USD 100-130k', '$100K – $130K'],
  ['US SF Bay Area (Metro Zone 3): $185,000 - $255,000 USD', '$185K – $255K'],
  ['$229,363/year - $240,460/year', '$229K – $240K'],
  ['30.91 - 54.18 USD hourly', '$31 – $54 / hr'],
  ['$17-$19', '$17-$19'],
  ['Canada Pay Range: 216,800 - 293,300 CAD', 'Canada Pay Range: 216,800 - 293,300 CAD'],
  ['$60,500', '$60,500'],
  ['Competitive', 'Competitive'],
])('%s', (written, shown) => {
  expect(formatSalary(written)).toBe(shown);
});
