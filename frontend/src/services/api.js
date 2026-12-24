// Giao diện chỉ gọi API, không chứa logic đánh giá.

async function handle(res) {
  const text = await res.text()
  let data
  try { data = text ? JSON.parse(text) : null } catch { data = text }
  if (!res.ok) {
    const detail = data && data.detail
    const msg = typeof detail === 'string' ? detail : detail?.message || JSON.stringify(detail ?? data)
    throw new Error(`${res.status}: ${msg}`)
  }
  return data
}

export const api = {
  health: () => fetch('/api/health').then(handle),

  upload: (video, reference, brief) => {
    const fd = new FormData()
    fd.append('video', video)
    if (reference) fd.append('reference', reference)
    fd.append('brief', JSON.stringify(brief))
    return fetch('/api/videos', { method: 'POST', body: fd }).then(handle)
  },

  evaluate: (videoId, judges, mock) =>
    fetch('/api/evaluations', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ video_id: videoId, judges, mock }),
    }).then(handle),

  result: (videoId) => fetch(`/api/evaluations/${videoId}`).then(handle),
  feedback: (videoId) => fetch(`/api/feedback/${videoId}`).then(handle),
  repair: (videoId, { mock, judges } = {}) =>
    fetch('/api/repairs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ video_id: videoId, mock: !!mock, ...(judges ? { judges } : {}) }),
    }).then(handle),
  getRepair: (repairId) => fetch(`/api/repairs/${repairId}`).then(handle),
  uploadRegenerated: (repairId, video) => {
    const fd = new FormData()
    fd.append('video', video)
    return fetch(`/api/repairs/${repairId}/regenerated`, { method: 'POST', body: fd }).then(handle)
  },
  repairVideoUrl: (repairId, videoId) => `/api/repairs/${repairId}/videos/${videoId}`,
  frameUrl: (videoId, evidence) => `/api/frames/${videoId}/${String(evidence).replace(/^frames\//, '')}`,
}
