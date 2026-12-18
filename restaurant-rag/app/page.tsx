'use client';

import { useState, useEffect } from "react"

type Message = {
  role: 'user' | 'assistant'
  content: string
}

export default function Home() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('')
  const [uploadStatus, setUploadStatus] = useState('')
  const [menus, setMenus] = useState<string[]>([])
  const [token, setToken] = useState('')
  const [isLoggedIn, setIsLoggedIn] = useState(false)
  const [loginInput, setLoginInput] = useState({ username: '', password: '' })
  const [showLogin, setShowLogin] = useState(false)
  const [answer, setAnswer] = useState("")
  const [threadId] = useState(() => {
    if (typeof window === 'undefined') return ''
    const saved = localStorage.getItem('threadId')
    if (saved) return saved
    const fresh = crypto.randomUUID()
    localStorage.setItem('threadId', fresh)
    return fresh
  })

  useEffect(() => {
    fetch('http://localhost:8000/menus')
      .then(res => res.json())
      .then(data => setMenus(data.menus || []))
  }, [])

  const Upload = async (file: File) => {
    const formData = new FormData()
    formData.append('file', file)
    setUploadStatus('Uploading...')
    const res = await fetch('http://localhost:8000/upload', {
      headers: { 'Authorization': `Bearer ${token}` },
      method: 'POST',
      body: formData
    })
    setUploadStatus('Menu uploaded!')
    const res2 = await fetch('http://localhost:8000/menus')
    const data = await res2.json()
    setMenus(data.menus || [])
  }

  async function askAgent(question: string) {
    setAnswer("")
    const res = await fetch('http://localhost:8000/agent', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, thread_id: threadId })
  })

    const reader = res.body?.getReader()
    if (!reader) return
    const decoder = new TextDecoder()
    while(true) {
      const { done, value } = await reader.read()
      if (done) break
      const text = decoder.decode(value)
      setAnswer(prev => prev + text)
    }
  }


  const deleteMenu = async (name: string) => {
    await fetch(`http://localhost:8000/menus/${name}`, {
      headers: { 'Authorization': `Bearer ${token}` },
      method: 'DELETE'
    })
    setMenus(prev => prev.filter(m => m !== name))
  }

  const login = async () => {
    try {
      const res = await fetch(
        `http://localhost:8000/login?username=${loginInput.username}&password=${loginInput.password}`,
        { method: 'POST' }
      )
      const token = await res.json()
      setToken(token)
      setIsLoggedIn(true)
      setShowLogin(false)
    } catch (error) {
      console.error(error)
    }
  }

  return (
    <div>
      <h1 className="text-3xl font-bold mb-2">Chios Restaurants</h1>

      <div className="w-full max-w-3xl flex flex-col gap-4 mb-4 h-[60vh] overflow-y-auto">
        {messages.map((m, i) => (
          <div key={i} className={`p-4 rounded-lg ${m.role === 'user' ? 'bg-[#1a3a5c] ml-16' : 'bg-[#112240] mr-16'}`}>
            <p className="text-xs text-[#7ab8e8] mb-1">{m.role === 'user' ? 'You' : 'Assistant'}</p>
           <p className="whitespace-pre-wrap">{m.content}</p>
          </div>
        ))}
        {answer && (
    <div className="p-4 rounded-lg bg-[#112240] mr-16">
      <p className="text-xs text-[#7ab8e8] mb-1">Assistant</p>
      <p className="whitespace-pre-wrap">{answer}</p>
    </div>
      )}
      </div>

      <input
        type="file"
        accept=".pdf"
        id="fileInput"
        className="hidden"
        onChange={(e) => e.target.files && Upload(e.target.files[0])}
      />

      {menus.map((m, i) => (
        <div key={i} className="flex items-center gap-2">
          <button
           className="flex-1 p-2 rounded-lg text-left bg-[#112240]"
          >
            {m.replace(".html", "").replace(".pdf", "")}
          </button>
          {isLoggedIn && (
            <button className="px-2 py-2 text-red-400" onClick={() => deleteMenu(m)}>
              🗑️
            </button>
          )}
        </div>
      ))}

      {isLoggedIn ? (
        <button
          className="px-4 py-2 bg-[#112240] border border-[#1a3a5c] rounded-lg"
          onClick={() => document.getElementById('fileInput')?.click()}
        >
          📄 Upload Menu
        </button>
      ) : (
        <button
          className="px-4 py-2 bg-[#112240] border border-[#1a3a5c] rounded-lg"
          onClick={() => setShowLogin(true)}
        >
          🔐 Admin Login
        </button>
      )}

      {showLogin && (
        <div className="flex flex-col gap-4 p-8 bg-[#112240] rounded-lg mt-4">
          <h2 className="text-xl font-bold">Admin Login</h2>
          <input
            className="p-2 rounded-lg bg-[#1a3a5c] border border-[#1a3a5c]"
            placeholder="Username"
            onChange={(e) => setLoginInput(prev => ({ ...prev, username: e.target.value }))}
          />
          <input
            type="password"
            className="p-2 rounded-lg bg-[#1a3a5c] border border-[#1a3a5c]"
            placeholder="Password"
            onChange={(e) => setLoginInput(prev => ({ ...prev, password: e.target.value }))}
          />
          <button className="px-4 py-2 bg-[#1a3a5c] rounded-lg" onClick={login}>
            Login
          </button>
        </div>
      )}

      <p className="text-xs text-[#7ab8e8]">{uploadStatus}</p>

      <div className="flex gap-2 w-full max-w-3xl">
        <input
          className="flex-1 p-2 rounded-lg bg-[#112240] border border-[#1a3a5c]"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && askAgent(input)}
          placeholder="Ask your question..."
        />
        <button className="px-4 py-2 bg-[#1a3a5c] rounded-lg" onClick={() => askAgent(input)} >
          Send
        </button>
      </div>
    </div>
  )
}