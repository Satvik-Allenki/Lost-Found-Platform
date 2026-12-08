import api from './api'

export const itemsService = {
  async createLostItem(formData) {
    const { data } = await api.post('/api/lost-items', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return data
  },
  async getLostItems(params = {}) {
    const { data } = await api.get('/api/lost-items', { params })
    return data
  },
  async getLostItem(id) {
    const { data } = await api.get(`/api/lost-items/${id}`)
    return data
  },
  async deleteLostItem(id) {
    const { data } = await api.delete(`/api/lost-items/${id}`)
    return data
  },
  async createFoundItem(formData) {
    const { data } = await api.post('/api/found-items', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return data
  },
  async getFoundItems(params = {}) {
    const { data } = await api.get('/api/found-items', { params })
    return data
  },
  async getFoundItem(id) {
    const { data } = await api.get(`/api/found-items/${id}`)
    return data
  },
  async deleteFoundItem(id) {
    const { data } = await api.delete(`/api/found-items/${id}`)
    return data
  },
}

