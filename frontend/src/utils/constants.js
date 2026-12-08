export const ITEM_CATEGORIES = [
  'Backpack',
  'Wallet',
  'ID Card',
  'Electronics',
  'Keys',
  'Books & Notes',
  'Water Bottle',
  'Accessories',
  'Clothing',
  'Other',
]

export const CAMPUS_LOCATIONS = [
  'Main Library',
  'Student Union Building',
  'Science & Engineering Hall',
  'Central Cafeteria',
  'Sports Complex',
  'North Dormitory Quad',
  'South Parking Lot',
  'Auditorium Lobby',
]

export const STATUS_STYLES = {
  active: 'bg-blue-50 text-blue-700 border-blue-200',
  matched: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  verifying: 'bg-amber-50 text-amber-700 border-amber-200',
  recovering: 'bg-purple-50 text-purple-700 border-purple-200',
  recovered: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  closed: 'bg-slate-100 text-slate-600 border-slate-200',
  high_confidence: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  medium_confidence: 'bg-amber-50 text-amber-700 border-amber-200',
  low_confidence: 'bg-slate-100 text-slate-600 border-slate-200',
  admin_review: 'bg-orange-50 text-orange-700 border-orange-200',
  pending: 'bg-amber-50 text-amber-700 border-amber-200',
  passed: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  uncertain: 'bg-orange-50 text-orange-700 border-orange-200',
  failed: 'bg-rose-50 text-rose-700 border-rose-200',
}

export function formatDateTime(isoString) {
  if (!isoString) return '—'
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return isoString
  return date.toLocaleString(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  })
}

