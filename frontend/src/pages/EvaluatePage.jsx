import { useEffect, useState } from 'react'
import { api } from '../services/api.js'
import HealthBar from '../components/HealthBar.jsx'
import UploadForm from '../components/UploadForm.jsx'
import ResultView from '../components/ResultView.jsx'

export default function EvaluatePage() {
  const [health, setHealth] = useState(null)
  const [healthErr, setHealthErr] = useState(null)
  const [busy, setBusy] = useState(null) // null | 'upload' | 'evaluate'
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)
  const [lookupId, setLookupId] = useState('')

  useEffect(() => {
    api.health().then(setHealth).catch((e) => setHealthErr(e.message))
  }, [])

  async function run({ video, reference, brief, judges, mock }) {
    setError(null)
    setResult(null)
    try {
      setBusy('upload')
      const { video_id } = await api.upload(video, reference, brief)
      setBusy('evaluate')
      setResult(await api.evaluate(video_id, judges, mock))
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(null)
    }
  }

  async function lookup(e) {
    e.preventDefault()
    if (!lookupId.trim()) return
    setError(null)
    try {
      setResult(await api.result(lookupId.trim()))
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="page">
      <header className="top">
        <div>
          <h1>Đánh giá video quảng bá do AI tạo</h1>
          <p className="muted">Bản demo · quyết định READY / REVIEW / NOT READY kèm bằng chứng · ngưỡng chưa hiệu chỉnh</p>
        </div>
        <form className="lookup" onSubmit={lookup}>
          <input placeholder="Mở kết quả theo video_id" value={lookupId} onChange={(e) => setLookupId(e.target.value)} />
          <button type="submit" className="secondary">Mở</button>
        </form>
      </header>

      <HealthBar health={health} error={healthErr} />

      <main className="grid">
        <section className="card">
          <h2>1. Tải lên</h2>
          <UploadForm onSubmit={run} busy={!!busy} health={health} />
        </section>
        <section className="result-col">
          {busy && (
            <div className="card center">
              <div className="spinner" />
              <p>{busy === 'upload' ? 'Đang tải lên…' : 'Đang đánh giá (trích khung, đo chuyển động, gọi model chấm)…'}</p>
            </div>
          )}
          {error && <div className="card alert">Lỗi: {error}</div>}
          {!busy && !result && !error && (
            <div className="card center muted">Chọn video và brief rồi bấm “Đánh giá”. Kết quả hiện ở đây.</div>
          )}
          {result && !busy && <ResultView result={result} />}
        </section>
      </main>
    </div>
  )
}
