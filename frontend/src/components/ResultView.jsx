import { useState } from 'react'
import { api } from '../services/api.js'

// Sáu nhóm theo đặc tả v1.1 mục 3.1
const CRIT = {
  C01: 'Nhận diện thương hiệu',
  C02: 'Độ chính xác sản phẩm',
  C03: 'Chất lượng hình ảnh',
  C04: 'Nội dung và thông điệp',
  C05: 'Nhất quán thời gian, chuyển động',
  C06: 'Hiệu quả truyền thông',
}
const ADVISORY = new Set(['C06'])
const GATE = {
  G1: 'Tệp phát được', G2: 'Tỉ lệ, độ dài, độ phân giải', G3: 'Chữ trên hình khớp từng ký tự (OCR)', G4: 'Lời hứa, từ cấm',
  G5: 'Logo', G6: 'Sản phẩm khớp ảnh master', G7: 'Màu nhận diện',
}
const STATUS_VI = { pass: 'đạt', fail: 'trượt', uncertain: 'không chắc', not_measured: 'không đo được' }
const SOURCE_VI = { judges: 'model', motion: 'đo chuyển động', mock: 'MẪU' }

function Lightbox({ src, caption, onClose }) {
  if (!src) return null
  return (
    <div className="lightbox" onClick={onClose}>
      <figure onClick={(e) => e.stopPropagation()}>
        <img src={src} alt={caption} />
        <figcaption>{caption} <button className="secondary" onClick={onClose}>Đóng</button></figcaption>
      </figure>
    </div>
  )
}

export default function ResultView({ result: r }) {
  const [zoom, setZoom] = useState(null)
  const [showJson, setShowJson] = useState(false)
  const [feedback, setFeedback] = useState(null)
  const layers = r.layers || {}
  const hasMock = Object.values(layers).includes('mock')
  const decClass = { READY: 'ready', REVIEW: 'review', 'NOT READY': 'notready' }[r.decision] || 'review'
  const meta = r.meta || {}

  async function loadFeedback() {
    setFeedback(feedback ? null : await api.feedback(r.video_id))
  }

  return (
    <div className="result">
      {hasMock && (
        <div className="mock-banner">
          DỮ LIỆU MẪU — tầng model chấm không chạy thật ({meta.mock_reason || 'chế độ mẫu'}). Điểm đánh dấu “MẪU” không phải kết quả chấm.
        </div>
      )}

      <div className={`card decision ${decClass}`}>
        <div className="decision-main">
          <span className="decision-label">{r.decision}</span>
          <div className="decision-stats">
            <div title="Dùng trong điều kiện READY; C06 chỉ tư vấn nên không tính"><span className="muted">Điểm C01–C05</span><b>{r.ready_score ?? '—'}</b></div>
            <div title="Gồm cả C06; chỉ để xếp hạng, không dùng để quyết định"><span className="muted">Điểm xếp hạng</span><b>{r.rank_score ?? '—'}{r.rank_score_uses_mock ? ' (có điểm mẫu)' : ''}</b></div>
            <div title="Chỉ số đồng thuận heuristic giữa hai model, chưa phải độ tin cậy đã hiệu chỉnh"><span className="muted">Đồng thuận model</span><b>{(r.judge_agreement ?? r.confidence) != null ? (r.judge_agreement ?? r.confidence).toFixed(2) : '—'}</b></div>
          </div>
        </div>
        <p className="reason">{r.decision_reason}</p>
        <div className="layers">
          {Object.entries(layers).map(([k, v]) => (
            <span key={k} className={`layer layer-${v}`}>{k}: {v === 'mock' ? 'MẪU' : v}</span>
          ))}
        </div>
        <p className="muted small">video_id: <code>{r.video_id}</code> · rubric {meta.rubric_version} · prompt {meta.prompt_version} · ngưỡng {meta.thresholds_version} · {meta.elapsed_seconds}s</p>
      </div>

      <div className="card">
        <h2>Cổng</h2>
        <table>
          <thead><tr><th>Cổng</th><th>Trạng thái</th><th>Số đo / ghi chú</th></tr></thead>
          <tbody>
            {r.gates.map((g) => (
              <tr key={g.id}>
                <td><b>{g.id}</b> {GATE[g.id]} {g.required && <span className="tag">bắt buộc</span>}</td>
                <td><span className={`status s-${g.status}`}>{STATUS_VI[g.status] || g.status}</span></td>
                <td className="small">
                  {g.measured && <span>{Object.entries(g.measured).filter(([k]) => k !== 'parts').map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join('×') : v}`).join(' · ')} </span>}
                  {g.by_judge && <span>{Object.entries(g.by_judge).map(([k, v]) => `${k}: ${v}`).join(' · ')} </span>}
                  {g.note && <span className="muted">{g.note}</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card">
        <h2>Điểm (1–5)</h2>
        <table>
          <thead><tr><th>Nhóm</th><th>Điểm</th><th>Nguồn</th></tr></thead>
          <tbody>
            {Object.keys(CRIT).map((c) => {
              const s = r.scores?.[c]
              const src = r.score_sources?.[c]
              return (
                <tr key={c} className={src === 'mock' ? 'row-mock' : ''}>
                  <td><b>{c}</b> {CRIT[c]} {ADVISORY.has(c) && <span className="tag">chỉ tư vấn</span>}</td>
                  <td><span className={`score ${s == null ? '' : s <= 2 ? 'bad' : s <= 3 ? 'mid' : 'good'}`}>{s ?? 'không đo được'}</span></td>
                  <td className="small">{src ? SOURCE_VI[src] || src : '—'}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
        {r.disagreements?.length > 0 && (
          <p className="warn small">Bất đồng giữa hai model: {r.disagreements.map((d) => `${d.criterion} ${JSON.stringify(d.values)}`).join('; ')}</p>
        )}
      </div>

      <div className="card">
        <h2>Lỗi và bằng chứng ({r.issues.length})</h2>
        {r.issues.length === 0 && <p className="muted">Không có lỗi nào được ghi nhận.</p>}
        <ul className="issues">
          {r.issues.map((i, n) => (
            <li key={n} className={`issue sev-${i.severity}`}>
              {i.evidence ? (
                <img src={api.frameUrl(r.video_id, i.evidence)} alt="" onClick={() => setZoom({ src: api.frameUrl(r.video_id, i.evidence), caption: `${i.timestamp} · ${i.description}` })} />
              ) : <div className="noimg">không có khung</div>}
              <div>
                <div className="issue-head">
                  <span className={`sev`}>{i.severity}</span>
                  <b>{i.timestamp || '—'}</b>
                  <span className="muted">{i.category}{i.criterion ? ` · ${i.criterion}` : ''}{i.gate ? ` · ${i.gate}` : ''} · nguồn: {i.source}</span>
                </div>
                <p>{i.description}</p>
              </div>
            </li>
          ))}
        </ul>
      </div>

      {r.frames?.judge?.length > 0 && (
        <div className="card">
          <h2>Khung gửi cho model chấm</h2>
          <div className="strip">
            {r.frames.judge.map((n) => (
              <figure key={n} onClick={() => setZoom({ src: api.frameUrl(r.video_id, n), caption: n })}>
                <img src={api.frameUrl(r.video_id, n)} alt={n} />
                <figcaption>{(parseInt(n.slice(2), 10) / 1000).toFixed(2)}s</figcaption>
              </figure>
            ))}
          </div>
          {r.frames.scene_boundaries?.length > 0 && <p className="small muted">Chuyển cảnh phát hiện tại: {r.frames.scene_boundaries.map((t) => `${t}s`).join(', ')}</p>}
        </div>
      )}

      {(meta.pipeline_errors?.length > 0 || Object.keys(meta.judge_errors || {}).length > 0) && (
        <div className="card">
          <h2>Ghi chú hệ thống</h2>
          <ul className="small">
            {(meta.pipeline_errors || []).map((e, n) => <li key={n}>{e}</li>)}
            {Object.entries(meta.judge_errors || {}).map(([k, v]) => <li key={k}><b>{k}</b>: {v}</li>)}
          </ul>
        </div>
      )}

      <div className="card actions">
        <button className="secondary" onClick={loadFeedback}>{feedback ? 'Ẩn' : 'Xem'} phản hồi có cấu trúc</button>
        <button className="secondary" onClick={() => setShowJson(!showJson)}>{showJson ? 'Ẩn' : 'Xem'} JSON kết quả</button>
        {feedback && <pre>{JSON.stringify(feedback, null, 2)}</pre>}
        {showJson && <pre>{JSON.stringify(r, null, 2)}</pre>}
      </div>

      <Lightbox src={zoom?.src} caption={zoom?.caption} onClose={() => setZoom(null)} />
    </div>
  )
}
