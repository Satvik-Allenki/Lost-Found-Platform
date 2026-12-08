import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Lock, UploadCloud } from 'lucide-react'
import { AlertBanner } from '../components/UIStates'
import { AppLayout } from '../layouts/AppLayout'
import { extractApiError } from '../services/api'
import { itemsService } from '../services/itemsService'
import { CAMPUS_LOCATIONS, ITEM_CATEGORIES } from '../utils/constants'

export function ReportLostPage() {
  const navigate = useNavigate()
  const [form, setForm] = useState({
    item_name: '',
    category: 'Backpack',
    description: '',
    color: '',
    brand: '',
    location: '',
    lost_at: '',
    private_features: '',
  })
  const [imageFile, setImageFile] = useState(null)
  const [previewUrl, setPreviewUrl] = useState('')
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const handleImageChange = (e) => {
    const file = e.target.files?.[0]
    if (!file) {
      setImageFile(null)
      setPreviewUrl('')
      return
    }
    if (file.size > 5 * 1024 * 1024) {
      setError('Image must be 5 MB or smaller.')
      return
    }
    setError('')
    setImageFile(file)
    setPreviewUrl(URL.createObjectURL(file))
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setSuccess('')
    setSubmitting(true)
    try {
      const fd = new FormData()
      fd.append('item_name', form.item_name)
      fd.append('category', form.category)
      fd.append('description', form.description)
      fd.append('color', form.color)
      if (form.brand.trim()) fd.append('brand', form.brand.trim())
      fd.append('location', form.location)
      fd.append('lost_at', new Date(form.lost_at).toISOString())
      fd.append('private_features', form.private_features)
      if (imageFile) fd.append('image', imageFile)

      await itemsService.createLostItem(fd)
      setSuccess('Lost item report submitted! Redirecting to your reports...')
      setTimeout(() => navigate('/my-reports'), 900)
    } catch (err) {
      setError(extractApiError(err, 'Failed to submit lost item report.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AppLayout>
      <div className="max-w-3xl mx-auto">
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-slate-900">Report a Lost Item</h1>
          <p className="text-sm text-slate-500 mt-1">
            Provide accurate details so our multi-agent system can match your item against found reports.
          </p>
        </div>

        <div className="space-y-4 mb-6">
          <AlertBanner type="error" message={error} onDismiss={() => setError('')} />
          <AlertBanner type="success" message={success} />
        </div>

        <form
          onSubmit={handleSubmit}
          className="bg-white border border-slate-200 rounded-2xl p-6 sm:p-8 space-y-5"
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
            <div>
              <label htmlFor="lost-name" className="block text-sm font-medium text-slate-700 mb-1">
                Item Name *
              </label>
              <input
                id="lost-name"
                type="text"
                required
                minLength={2}
                value={form.item_name}
                onChange={(e) => setForm({ ...form, item_name: e.target.value })}
                placeholder="e.g., Black Nike Backpack"
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>

            <div>
              <label htmlFor="lost-cat" className="block text-sm font-medium text-slate-700 mb-1">
                Category *
              </label>
              <select
                id="lost-cat"
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
              >
                {ITEM_CATEGORIES.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
            <div>
              <label htmlFor="lost-color" className="block text-sm font-medium text-slate-700 mb-1">
                Primary Color *
              </label>
              <input
                id="lost-color"
                type="text"
                required
                minLength={2}
                value={form.color}
                onChange={(e) => setForm({ ...form, color: e.target.value })}
                placeholder="e.g., Black"
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>

            <div>
              <label htmlFor="lost-brand" className="block text-sm font-medium text-slate-700 mb-1">
                Brand (optional)
              </label>
              <input
                id="lost-brand"
                type="text"
                value={form.brand}
                onChange={(e) => setForm({ ...form, brand: e.target.value })}
                placeholder="e.g., Nike, Apple, Hydro Flask"
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
            <div>
              <label htmlFor="lost-loc" className="block text-sm font-medium text-slate-700 mb-1">
                Lost Location *
              </label>
              <input
                id="lost-loc"
                type="text"
                required
                minLength={2}
                list="campus-locations-list"
                value={form.location}
                onChange={(e) => setForm({ ...form, location: e.target.value })}
                placeholder="e.g., Main Library 2nd Floor"
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
              <datalist id="campus-locations-list">
                {CAMPUS_LOCATIONS.map((loc) => (
                  <option key={loc} value={loc} />
                ))}
              </datalist>
            </div>

            <div>
              <label htmlFor="lost-at" className="block text-sm font-medium text-slate-700 mb-1">
                Lost Date &amp; Approximate Time *
              </label>
              <input
                id="lost-at"
                type="datetime-local"
                required
                value={form.lost_at}
                onChange={(e) => setForm({ ...form, lost_at: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
          </div>

          <div>
            <label htmlFor="lost-desc" className="block text-sm font-medium text-slate-700 mb-1">
              Public Item Description *
            </label>
            <textarea
              id="lost-desc"
              rows={3}
              required
              minLength={5}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              placeholder="Describe visible appearance, compartments, stickers, or general condition..."
              className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label htmlFor="lost-private" className="flex items-center gap-1.5 text-sm font-medium text-slate-700 mb-1">
              <Lock className="w-4 h-4 text-amber-600" />
              Additional Identifying Characteristics (Private) *
            </label>
            <textarea
              id="lost-private"
              rows={2}
              required
              minLength={3}
              value={form.private_features}
              onChange={(e) => setForm({ ...form, private_features: e.target.value })}
              placeholder="Hidden marks, inner pocket contents, serial numbers, or personal keychains..."
              className="w-full rounded-lg border border-amber-300 bg-amber-50/40 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-amber-500"
            />
            <p className="text-xs text-slate-500 mt-1">
              Never displayed publicly. Used exclusively by the Ownership Verification Agent and Admins.
            </p>
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-2">
              Reference Image (optional, JPG/PNG/WEBP, max 5 MB)
            </label>
            <label className="flex flex-col items-center justify-center border-2 border-dashed border-slate-300 rounded-xl p-6 cursor-pointer hover:border-indigo-400 hover:bg-slate-50 transition-colors">
              <UploadCloud className="w-7 h-7 text-slate-400 mb-2" />
              <span className="text-sm font-medium text-slate-700">
                {imageFile ? imageFile.name : 'Click to attach an item photo'}
              </span>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={handleImageChange}
                className="hidden"
              />
            </label>
            {previewUrl && (
              <img
                src={previewUrl}
                alt="Lost item preview"
                className="mt-3 h-40 w-auto rounded-lg border border-slate-200 object-cover"
              />
            )}
          </div>

          <div className="pt-2 flex justify-end">
            <button
              type="submit"
              disabled={submitting}
              className="px-6 py-2.5 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 disabled:opacity-60"
            >
              {submitting ? 'Submitting Report...' : 'Submit Lost Report'}
            </button>
          </div>
        </form>
      </div>
    </AppLayout>
  )
}

