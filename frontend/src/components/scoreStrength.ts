const STRONG_SCORE = 70;
const FAIR_SCORE = 40;

export type ScoreStrength = 'strong' | 'fair' | 'weak';

export function readScoreStrength(score: number | null): ScoreStrength {
  if (score !== null && score >= STRONG_SCORE) return 'strong';
  if (score !== null && score >= FAIR_SCORE) return 'fair';
  return 'weak';
}
