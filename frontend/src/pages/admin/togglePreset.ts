export function togglePreset(presetIds: readonly number[], id: number): number[] {
  const others = [];
  for (const other of presetIds) if (other !== id) others.push(other);
  return others.length === presetIds.length ? [...presetIds, id] : others;
}
