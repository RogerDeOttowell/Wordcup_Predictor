import { useState, useEffect, useRef } from 'react'
import { api } from '../api'

interface Message {
  role: 'user' | 'assistant'
  content: string
}

export default function Chat() {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [aiAvailable, setAiAvailable] = useState<boolean | null>(null)
  const [suggestions, setSuggestions] = useState<string[]>([])
  const chatEndRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    // 检查 AI 状态
    api.chatStatus().then(res => {
      setAiAvailable(res.data?.available ?? false)
    }).catch(() => setAiAvailable(false))

    // 获取推荐问题
    api.chatSuggestions().then(res => {
      setSuggestions(res.data || [])
    }).catch(() => {})
  }, [])

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function send(text?: string) {
    const msg = (text ?? input).trim()
    if (!msg) return
    setInput('')
    setLoading(true)

    const userMsg: Message = { role: 'user', content: msg }
    setMessages(prev => [...prev, userMsg])

    try {
      const history = messages.map(m => ({ role: m.role, content: m.content }))
      const res = await api.chatSend(msg, history)
      setMessages(prev => [...prev, { role: 'assistant', content: res.data.reply }])
    } catch (e: any) {
      setMessages(prev => [...prev, { role: 'assistant', content: '请求失败: ' + e.message }])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="page" style={{ display: 'flex', flexDirection: 'column', height: 'calc(100vh - 80px)' }}>
      <h2 className="page-title">AI 世界杯分析师</h2>

      {aiAvailable === false && (
        <div className="error" style={{ marginBottom: 16 }}>
          Qwen API Key 未配置。请在 <code>backend/.env</code> 中设置 <code>QWEN_API_KEY</code>。
        </div>
      )}

      {/* 聊天消息区 */}
      <div className="chat-messages" style={{
        flex: 1, overflowY: 'auto', background: 'var(--bg-card)', border: '1px solid var(--border)',
        borderRadius: 'var(--radius)', padding: 16, marginBottom: 16,
      }}>
        {messages.length === 0 && (
          <div style={{ color: 'var(--text-dim)', textAlign: 'center', paddingTop: 40 }}>
            <div style={{ fontSize: 40, marginBottom: 12 }}>⚽</div>
            <div style={{ fontSize: 16, marginBottom: 8 }}>你好！我是世界杯预测分析师</div>
            <div style={{ fontSize: 13 }}>试试问我关于球队、比赛、预测的问题吧</div>
            {suggestions.length > 0 && (
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, justifyContent: 'center', marginTop: 20 }}>
                {suggestions.map((s, i) => (
                  <button key={i} className="btn" style={{ fontSize: 13 }} onClick={() => send(s)}>{s}</button>
                ))}
              </div>
            )}
          </div>
        )}

        {messages.map((m, i) => (
          <div key={i} style={{
            display: 'flex', justifyContent: m.role === 'user' ? 'flex-end' : 'flex-start',
            marginBottom: 12,
          }}>
            <div style={{
              maxWidth: '75%', padding: '10px 14px', borderRadius: 12,
              background: m.role === 'user' ? 'var(--accent)' : 'var(--bg-hover)',
              color: m.role === 'user' ? '#fff' : 'var(--text)',
              whiteSpace: 'pre-wrap', lineHeight: 1.6, fontSize: 14,
            }}>
              {m.content}
            </div>
          </div>
        ))}

        {loading && (
          <div style={{ display: 'flex', justifyContent: 'flex-start', marginBottom: 12 }}>
            <div style={{
              padding: '10px 14px', borderRadius: 12, background: 'var(--bg-hover)',
              color: 'var(--text-dim)', fontSize: 14,
            }}>
              思考中...
            </div>
          </div>
        )}
        <div ref={chatEndRef} />
      </div>

      {/* 输入区 */}
      <div style={{ display: 'flex', gap: 8 }}>
        <input
          className="input"
          style={{ flex: 1, padding: '12px 16px', fontSize: 15 }}
          placeholder="输入你的问题..."
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() } }}
          disabled={loading}
        />
        <button className="btn btn-primary" style={{ padding: '12px 24px' }} onClick={() => send()} disabled={loading || !input.trim()}>
          发送
        </button>
      </div>
    </div>
  )
}
