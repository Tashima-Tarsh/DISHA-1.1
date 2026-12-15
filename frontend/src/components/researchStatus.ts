type Row = Record<string, unknown>
export function readinessLabel(data: Row) {
  if (data.owner_authenticated !== true || data.service !== 'research-runtime') return 'Research access unverified'
  if (data.status !== 'RESEARCH_SERVICE_READY_NOT_PRODUCTION_CERTIFIED') return 'Research dependencies unverified'
  return 'Research service ready'
}
export function recordPage(data: Row) {
  if (!Array.isArray(data.records) || data.records.some(r => !r || typeof r.record_id !== 'string' || !/^[a-f0-9]{32}$/.test(r.record_id))) throw Error('Invalid private record list')
  const token = data.next_token
  if (token != null && (typeof token !== 'string' || token.length === 0 || token.length > 2048)) throw Error('Invalid continuation token')
  return {items: data.records as Row[], next: typeof token === 'string' ? token : ''}
}
