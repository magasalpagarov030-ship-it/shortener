import { useCallback, useEffect, useMemo, useState } from 'react'
import './App.css'

const API_URL = 'http://localhost:8000'

function App() {
  const [token, setToken] = useState(localStorage.getItem('shorty_token') || '')
  const [user, setUser] = useState(null)
  const [links, setLinks] = useState([])
  const [creating, setCreating] = useState(false)
  const [form, setForm] = useState({ url: '', slug: '' })

  // registration fields required before TG confirmation
  const [reg, setReg] = useState({ email: '', phone: '' })

  const [authState, setAuthState] = useState({ code: '', bot_link: '', expires_at: '' })
  const [authStatus, setAuthStatus] = useState('idle')
  const [pollTimer, setPollTimer] = useState(null)

  const shortBase = useMemo(() => 'http://localhost:8000/r/', [])

  const headers = useMemo(
    () =>
      token
        ? { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' }
        : { 'Content-Type': 'application/json' },
    [token],
  )

  const loadLinks = useCallback(async () => {
    if (!token) return
    const res = await fetch(`${API_URL}/links`, { headers })
    if (!res.ok) return
    const data = await res.json()
    setLinks(data.items || [])
  }, [headers, token])

  const fetchMe = useCallback(async () => {
    if (!token) return
    try {
      const res = await fetch(`${API_URL}/users/me`, { headers })
      if (!res.ok) throw new Error('unauthorized')
      const data = await res.json()
      setUser(data)
      await loadLinks()
    } catch {
      setToken('')
      localStorage.removeItem('shorty_token')
    }
  }, [headers, loadLinks, token])

  useEffect(() => {
    fetchMe()
    return () => {
      if (pollTimer) clearTimeout(pollTimer)
    }
  }, [fetchMe, pollTimer])

  const requestLogin = async () => {
    setAuthStatus('pending')

    const res = await fetch(`${API_URL}/auth/request`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: reg.email, phone: reg.phone }),
    })

    const data = await res.json()
    setAuthState(data)
    startPolling(data.code)
  }

  const startPolling = (code) => {
    if (pollTimer) clearTimeout(pollTimer)
    const poll = async () => {
      const res = await fetch(`${API_URL}/auth/status?code=${code}`)
      if (!res.ok) return
      const data = await res.json()
      setAuthStatus(data.status)
      if (data.status === 'confirmed' && data.access_token) {
        setToken(data.access_token)
        localStorage.setItem('shorty_token', data.access_token)
        setAuthState({ code: '', bot_link: '', expires_at: '' })
        setUser(null)
        await fetchMe()
        return
      }
      setPollTimer(setTimeout(poll, 2000))
    }
    poll()
  }

  const createLink = async (e) => {
    e.preventDefault()
    if (!form.url) return
    setCreating(true)
    const res = await fetch(`${API_URL}/links`, {
      method: 'POST',
      headers,
      body: JSON.stringify({ target_url: form.url, slug: form.slug || null }),
    })
    if (res.ok) {
      setForm({ url: '', slug: '' })
      await loadLinks()
    }
    setCreating(false)
  }

  const deleteLink = async (id) => {
    await fetch(`${API_URL}/links/${id}`, { method: 'DELETE', headers })
    await loadLinks()
  }

  const logout = () => {
    setToken('')
    localStorage.removeItem('shorty_token')
    setUser(null)
    setLinks([])
  }

  const canRequestCode = reg.email.trim().length > 0 && reg.phone.trim().length > 0

  return (
    <div className="page">
      <header className="top">
        <div>
          <div className="logo">Shorty TG</div>
          <div className="subtitle">TG-бот подтверждает вход, ссылки сокращаются здесь.</div>
        </div>
        {token ? (
          <div className="user">
            <div>@{user?.username || 'tg-user'}</div>
            <button className="ghost" onClick={logout}>
              Выйти
            </button>
          </div>
        ) : null}
      </header>

      {!token ? (
        <section className="card">
          <h2>Регистрация / вход через Telegram</h2>

          <div className="form">
            <label>
              Email
              <input
                type="email"
                placeholder="name@example.com"
                value={reg.email}
                onChange={(e) => setReg({ ...reg, email: e.target.value })}
                required
              />
            </label>
            <label>
              Телефон
              <input
                type="tel"
                placeholder="+79991234567"
                value={reg.phone}
                onChange={(e) => setReg({ ...reg, phone: e.target.value })}
                required
              />
            </label>
          </div>

          <p>1) Заполни email и телефон.</p>
          <p>2) Нажми «Получить код» и отправь его в группу с ботом @SuperPuperMagaSalppBot.</p>

          <button onClick={requestLogin} className="primary" disabled={!canRequestCode}>
            Получить код
          </button>

          {authState.code ? (
            <div className="code-box">
              <div className="label">Код:</div>
              <div className="code">{authState.code}</div>
              <a href={authState.bot_link} target="_blank" rel="noreferrer" className="primary ghost">
                Открыть бота
              </a>
              <div className="status">Статус: {authStatus}</div>
            </div>
          ) : null}
        </section>
      ) : (
        <>
          <section className="card">
            <h2>Профиль</h2>
            <div className="subtitle">
              Email: <b>{user?.email}</b> · Телефон: <b>{user?.phone}</b>
            </div>
          </section>

          <section className="card">
            <h2>Создать короткую ссылку</h2>
            <form onSubmit={createLink} className="form">
              <label>
                Длинный URL
                <input
                  type="url"
                  placeholder="https://example.com/page"
                  value={form.url}
                  onChange={(e) => setForm({ ...form, url: e.target.value })}
                  required
                />
              </label>
              <label>
                Свой слаг (необязательно)
                <input
                  type="text"
                  placeholder="my-link"
                  value={form.slug}
                  onChange={(e) => setForm({ ...form, slug: e.target.value })}
                />
              </label>
              <button type="submit" className="primary" disabled={creating}>
                {creating ? 'Создаю...' : 'Сократить'}
              </button>
            </form>
          </section>

          <section className="card">
            <h2>Мои ссылки</h2>
            {links.length === 0 ? (
              <div className="empty">Еще нет ссылок</div>
            ) : (
              <div className="links">
                {links.map((link) => (
                  <div key={link.id} className="link">
                    <div className="link-main">
                      <div className="slug">
                        <a href={`${shortBase}${link.slug}`} target="_blank" rel="noreferrer">
                          {shortBase}
                          {link.slug}
                        </a>
                      </div>
                      <div className="target">{link.target_url}</div>
                    </div>
                    <div className="meta">
                      <span>Клики: {link.click_count}</span>
                      <button className="ghost" onClick={() => deleteLink(link.id)}>
                        Удалить
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  )
}

export default App
