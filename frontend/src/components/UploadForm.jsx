import { useState } from 'react'

const RATIOS = ['9:16', '16:9', '1:1', '4:5']

export default function UploadForm({ onSubmit, busy, health }) {
  const [video, setVideo] = useState(null)
  const [reference, setReference] = useState(null)
  const [f, setF] = useState({
    aspect_ratio: '9:16',
    duration_seconds: 5,
    duration_tolerance_seconds: 0.5,
    min_w: 720,
    min_h: 1280,
    approved_text: 'GOM NHO\nGiao hang toan quoc',
    has_audio: false,
    product_name: 'Binh gom men xanh',
    message: '',
  })
  const [judges, setJudges] = useState({ claude: true, openai: true })
  const [mock, setMock] = useState(false)
  const [briefFile, setBriefFile] = useState(null)

  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  async function submit(e) {
    e.preventDefault()
    if (!video) return
    let brief
    if (briefFile) {
      try {
        brief = JSON.parse(await briefFile.text())
      } catch {
        alert('Tệp brief JSON không đọc được')
        return
      }
    } else {
      brief = {
        aspect_ratio: f.aspect_ratio,
        duration_seconds: Number(f.duration_seconds),
      }
      if (f.duration_tolerance_seconds !== '') brief.duration_tolerance_seconds = Number(f.duration_tolerance_seconds)
      if (f.min_w && f.min_h) brief.min_resolution = [Number(f.min_w), Number(f.min_h)]
      const texts = f.approved_text.split('\n').map((s) => s.trim()).filter(Boolean)
      if (texts.length) brief.approved_text = texts
      if (f.has_audio) brief.has_audio = true
      if (f.product_name.trim()) brief.product_name = f.product_name.trim()
      if (f.message.trim()) brief.message = f.message.trim()
    }
    onSubmit({ video, reference, brief, judges: Object.keys(judges).filter((k) => judges[k]), mock })
  }

  return (
    <form className="form" onSubmit={submit}>
      <label>Video <span className="req">*</span>
        <input type="file" accept="video/*,.mp4,.mov,.webm,.mkv,.avi" onChange={(e) => setVideo(e.target.files[0] || null)} required />
      </label>
      <label>Ảnh master sản phẩm (tùy chọn)
        <input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => setReference(e.target.files[0] || null)} />
      </label>

      <fieldset>
        <legend>Brief</legend>
        <label>Hoặc chọn tệp brief JSON (ghi đè các ô bên dưới)
          <input type="file" accept=".json,application/json" onChange={(e) => setBriefFile(e.target.files[0] || null)} />
        </label>
        <div className={briefFile ? 'disabled' : ''}>
          <div className="row">
            <label>Tỉ lệ <span className="req">*</span>
              <select value={f.aspect_ratio} onChange={set('aspect_ratio')}>
                {RATIOS.map((r) => <option key={r}>{r}</option>)}
              </select>
            </label>
            <label>Độ dài (giây) <span className="req">*</span>
              <input type="number" step="0.1" min="0.1" value={f.duration_seconds} onChange={set('duration_seconds')} required={!briefFile} />
            </label>
            <label>Sai số (giây)
              <input type="number" step="0.1" min="0" value={f.duration_tolerance_seconds} onChange={set('duration_tolerance_seconds')} />
            </label>
          </div>
          <div className="row">
            <label>Độ phân giải tối thiểu — rộng
              <input type="number" value={f.min_w} onChange={set('min_w')} />
            </label>
            <label>cao
              <input type="number" value={f.min_h} onChange={set('min_h')} />
            </label>
          </div>
          <label>Tên sản phẩm
            <input value={f.product_name} onChange={set('product_name')} />
          </label>
          <label>Thông điệp
            <input value={f.message} onChange={set('message')} placeholder="(tùy chọn)" />
          </label>
          <label>Chữ được duyệt (mỗi dòng một mục)
            <textarea rows="3" value={f.approved_text} onChange={set('approved_text')} />
          </label>
          <label className="check">
            <input type="checkbox" checked={f.has_audio} onChange={set('has_audio')} /> Bắt buộc có âm thanh
          </label>
        </div>
      </fieldset>

      <fieldset>
        <legend>Model chấm</legend>
        <label className="check">
          <input type="checkbox" checked={judges.claude} onChange={(e) => setJudges({ ...judges, claude: e.target.checked })} />
          Claude {health && !health.claude_key && <span className="muted">(chưa có khóa)</span>}
        </label>
        <label className="check">
          <input type="checkbox" checked={judges.openai} onChange={(e) => setJudges({ ...judges, openai: e.target.checked })} />
          OpenAI {health && !health.openai_key && <span className="muted">(chưa có khóa)</span>}
        </label>
        <label className="check">
          <input type="checkbox" checked={mock} onChange={(e) => setMock(e.target.checked)} /> Ép chạy dữ liệu mẫu (không gọi API)
        </label>
        {health && (health.claude_key || health.openai_key) && !mock && (
          <p className="note">Khi gọi model thật, khung hình và ảnh master được gửi tới nhà cung cấp bên ngoài. Chỉ dùng tài sản được phép gửi đi.</p>
        )}
      </fieldset>

      <button type="submit" disabled={busy || !video}>{busy ? 'Đang chạy…' : 'Đánh giá'}</button>
    </form>
  )
}
