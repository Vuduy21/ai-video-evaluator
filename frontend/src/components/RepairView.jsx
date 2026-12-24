import { useState } from 'react'
import { api } from '../services/api.js'

// Vòng tự sửa (phương án A): hiển thị từng vòng, cách sửa, kết quả chấm lại, lý do giữ/bỏ.
const STATUS = {
  ready: { label: 'Đã sửa: READY', cls: 'ready', note: 'Bộ đánh giá (hai model thật) trả READY cho bản sửa.' },
  fixed_unverified: { label: 'Hết lỗi đo được', cls: 'review', note: 'Không còn lỗi đo bằng tệp, nhưng tầng model chưa chạy thật nên chưa được gọi là READY.' },
  awaiting_regeneration: { label: 'Cần tạo lại', cls: 'review', note: 'Lỗi không sửa cố định được. Hệ thống đã viết prompt sửa: tạo video mới rồi tải lên để chấm tiếp.' },
  needs_human: { label: 'Chuyển người duyệt', cls: 'notready', note: 'Hết cách tự sửa, hết ngân sách, hoặc còn lỗi mơ hồ.' },
  running: { label: 'Đang chạy', cls: 'review', note: '' },
  error: { label: 'Lỗi hệ thống', cls: 'notready', note: '' },
}
const HOW = { original: 'Bản gốc', deterministic: 'Sửa cố định (ffmpeg)', regenerated: 'Tạo lại' }
const DEC_CLS = { READY: 's-pass', REVIEW: 's-uncertain', 'NOT READY': 's-fail' }
const KIND_VI = {
  text: 'chữ sai / từ cấm', frame: 'sai tỉ lệ', resolution: 'độ phân giải', duration_long: 'quá dài', duration_short: 'quá ngắn',
  frozen: 'đứng hình', choppy: 'giật', flicker: 'nhấp nháy', motion_regen: 'nhảy hình', brand_logo: 'logo',
  product_shape: 'hình dạng sản phẩm', brand_color: 'màu thương hiệu', visual_artifact: 'lỗi hình ảnh', content: 'nội dung',
  unplayable: 'tệp hỏng', text_uncertain: 'OCR không chắc', judges_disagree: 'hai model lệch nhau',
}
const kv = (k) => KIND_VI[k] || KIND_VI[k?.replace('_uncertain', '')] || k

export default function RepairView({ videoId, mock, judges, initialJob = null }) {
  const [job, setJob] = useState(initialJob)
  const [busy, setBusy] = useState(null)
  const [error, setError] = useState(null)
  const [file, setFile] = useState(null)
  const [copied, setCopied] = useState(false)

  async function start() {
    setError(null); setBusy('Đang chạy vòng tự sửa (sửa → chấm lại → kiểm thoái lui)…')
    try { setJob(await api.repair(videoId, { mock, judges })) } catch (e) { setError(e.message) } finally { setBusy(null) }
  }
  async function upload() {
    if (!file) return
    setError(null); setBusy('Đang chấm video tạo lại…')
    try { setJob(await api.uploadRegenerated(job.repair_id, file)); setFile(null) } catch (e) { setError(e.message) } finally { setBusy(null) }
  }
  function copy(text) {
    navigator.clipboard?.writeText(text).then(() => { setCopied(true); setTimeout(() => setCopied(false), 1500) })
  }

  if (!job) {
    return (
      <div className="card repair-start">
        <h2>Tự sửa (phương án A)</h2>
        <p className="muted small">Chẩn đoán lỗi, sửa bằng ffmpeg những gì sửa được, chấm lại bằng chính bộ đánh giá này, bỏ bản sửa nếu làm hỏng thứ đang đạt. Lỗi cần tạo lại sẽ có prompt viết sẵn. Tệp gốc không bị ghi đè.</p>
        {mock && <p className="note">Đang ở chế độ mẫu: chỉ kiểm được lỗi đo bằng tệp (G1–G4, chuyển động); không thể kết luận READY.</p>}
        <button onClick={start} disabled={!!busy}>{busy ? 'Đang chạy…' : 'Chạy vòng tự sửa'}</button>
        {busy && <p className="muted small">{busy}</p>}
        {error && <p className="alert small">Lỗi: {error}</p>}
      </div>
    )
  }

  const st = STATUS[job.status] || STATUS.running
  const pend = job.pending_regeneration
  return (
    <div className="repair">
      <div className={`card decision ${st.cls}`}>
        <div className="decision-main">
          <span className="decision-label repair-label">{st.label}</span>
          <div className="decision-stats">
            <div><span className="muted">Vòng sửa</span><b>{job.iterations.length - 1}/{job.config.max_iterations}</b></div>
            <div><span className="muted">Tạo lại</span><b>{job.regenerations}/{job.config.max_regenerations}</b></div>
            <div><span className="muted">Bản bị loại</span><b>{job.iterations.filter((it) => !it.accepted).length}</b></div>
          </div>
        </div>
        <p className="reason">{job.final?.reason || st.note}</p>
        <p className="muted small">repair_id: <code>{job.repair_id}</code> · bản tốt nhất: <code>{job.best_video_id}</code> · ngưỡng {job.config.thresholds_version} · {job.config.prompt_rules}</p>
      </div>

      <div className="card">
        <h2>Các vòng</h2>
        <ol className="timeline">
          {job.iterations.map((it) => {
            const ev = it.evaluation
            return (
              <li key={it.n} className={`step ${it.accepted ? 'acc' : 'rej'}`}>
                <div className="step-head">
                  <b>#{it.n} {HOW[it.how] || it.how}</b>
                  {ev && <span className={`status ${DEC_CLS[ev.decision] || ''}`}>{ev.decision}</span>}
                  {it.n > 0 && <span className={`status ${it.accepted ? 's-pass' : 's-fail'}`}>{it.accepted ? 'giữ' : 'bỏ'}</span>}
                  {it.elapsed_seconds != null && <span className="muted small">{it.elapsed_seconds}s</span>}
                </div>
                <div className="step-body">
                  <div>
                    {it.actions.length > 0 && (
                      <ul className="acts">
                        {it.actions.map((a, i) => (
                          <li key={i} className={a.ok ? '' : 'warn'}>
                            <span className="tag">{kv(a.kind)}</span> <code>{a.strategy}</code> — {a.ok ? a.note : `lỗi: ${a.error}`}
                          </li>
                        ))}
                      </ul>
                    )}
                    {ev && (
                      <p className="small">
                        Lỗi chặn: {ev.blocking.length ? ev.blocking.map(kv).join(', ') : <span className="ok-text">không còn</span>}
                        {ev.ready_score != null && <> · điểm C01–C05 {ev.ready_score}</>}
                        {ev.judges_layer !== 'real' && <span className="tag">model: {ev.judges_layer === 'mock' ? 'MẪU' : ev.judges_layer}</span>}
                      </p>
                    )}
                    {it.rejection_reason && <p className="small warn">Lý do bỏ: {it.rejection_reason}</p>}
                    {it.regression?.soft?.length > 0 && <p className="small muted">Cảnh báo (không loại): {it.regression.soft.join('; ')}</p>}
                    {it.n === 0 && ev?.defects?.length > 0 && (
                      <ul className="acts small">
                        {ev.defects.map((d, i) => (
                          <li key={i}><span className="tag">{d.fix_class === 'deterministic' ? 'sửa cố định' : d.fix_class === 'regenerate' ? 'tạo lại' : 'người duyệt'}</span> {kv(d.kind)}: {d.why}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                  {it.video_id && (
                    <video className="step-video" src={api.repairVideoUrl(job.repair_id, it.video_id)} controls muted loop playsInline preload="metadata" />
                  )}
                </div>
              </li>
            )
          })}
        </ol>
      </div>

      {job.status === 'awaiting_regeneration' && pend && (
        <div className="card">
          <h2>Prompt tạo lại</h2>
          <p className="small muted">Sửa: {pend.addresses.map(kv).join(', ')} · {pend.settings.aspect_ratio}, {pend.settings.duration_seconds}s{pend.attach_reference ? ' · đính kèm ảnh master làm ảnh tham chiếu' : ''}</p>
          <pre className="prompt">{pend.prompt}</pre>
          <div className="actions">
            <button className="secondary" onClick={() => copy(pend.prompt)}>{copied ? 'Đã chép' : 'Chép prompt'}</button>
          </div>
          <div className="form regen-upload">
            <label>Video đã tạo lại
              <input type="file" accept="video/*" onChange={(e) => setFile(e.target.files[0] || null)} />
            </label>
            <button onClick={upload} disabled={!file || !!busy}>{busy ? 'Đang chấm…' : 'Tải lên và chấm tiếp'}</button>
          </div>
        </div>
      )}
      {busy && <div className="card center"><div className="spinner" /><p>{busy}</p></div>}
      {error && <div className="card alert">Lỗi: {error}</div>}
    </div>
  )
}
