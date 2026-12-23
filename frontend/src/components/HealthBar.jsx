function Item({ ok, label, note }) {
  return (
    <span className={`hb-item ${ok ? 'ok' : 'off'}`} title={note || ''}>
      <span className="dot" /> {label}
    </span>
  )
}

export default function HealthBar({ health, error }) {
  if (error) return <div className="healthbar alert">Không kết nối được backend (/api/health): {error}. Đã chạy uvicorn ở cổng 8000 chưa?</div>
  if (!health) return <div className="healthbar muted">Đang kiểm tra các tầng…</div>
  return (
    <div className="healthbar">
      <strong>Tầng đang chạy:</strong>
      <Item ok={health.ffprobe} label="ffprobe" />
      <Item ok={health.tesseract && health.tesseract_vie} label="Tesseract (vie)" note={health.tesseract_note} />
      <Item ok={health.claude_key} label={`Claude${health.claude_model ? ` · ${health.claude_model}` : ''}`} />
      <Item ok={health.openai_key} label={`OpenAI${health.openai_model ? ` · ${health.openai_model}` : ''}`} />
      <span className={`hb-mode mode-${health.judges_mode.startsWith('two') ? 'real' : health.judges_mode === 'mock' ? 'mock' : 'one'}`}>
        Model chấm: {health.judges_mode === 'mock' ? 'DỮ LIỆU MẪU' : health.judges_mode}
      </span>
    </div>
  )
}
