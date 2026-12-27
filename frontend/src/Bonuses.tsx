import { useEffect, useRef, useState } from 'react'
import { CloudSun, Mic, Users, Volume2 } from 'lucide-react'

const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
type Restaurant = { id: string; name: string }
type Dish = { id: string; name: string; price: number; safe_for_profile: boolean }
type Group = { invite_code: string; restaurant_id: string; status: string; total: number; is_owner?: boolean; items: { dish_id: string; name: string; quantity: number; guest_name: string }[] }

async function api(path: string, token: string, method = 'GET', body?: unknown) {
  const response = await fetch(API + path, {
    method,
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  })
  const data = await response.json()
  if (!response.ok) throw new Error(data.detail || data.error || 'Request failed')
  return data
}

export function VoiceControls({ onTranscript, latestReply }: { onTranscript: (text: string) => void; latestReply: string }) {
  const [speak, setSpeak] = useState(false)
  const [language, setLanguage] = useState('en-IN')
  const [status, setStatus] = useState('')
  const [listening, setListening] = useState(false)
  const [heard, setHeard] = useState('')
  const recognitionRef = useRef<any>(null)
  const transcriptReadyRef = useRef(false)
  useEffect(() => {
    if (!speak || !latestReply || latestReply === 'Thinking…' || !('speechSynthesis' in window)) return
    window.speechSynthesis.cancel()
    const utterance = new SpeechSynthesisUtterance(latestReply)
    utterance.lang = /[\u0900-\u097f]/.test(latestReply) ? 'hi-IN' : 'en-IN'
    window.speechSynthesis.speak(utterance)
  }, [latestReply, speak])
  function listen() {
    if (listening && recognitionRef.current) { recognitionRef.current.stop(); return }
    const browser = window as Window & { SpeechRecognition?: new () => any; webkitSpeechRecognition?: new () => any }
    const Recognition = browser.SpeechRecognition || browser.webkitSpeechRecognition
    if (!Recognition) { setStatus('Voice input is unavailable here. Please type your message.'); return }
    const recognition = new Recognition()
    recognitionRef.current = recognition
    recognition.lang = language
    recognition.interimResults = true
    recognition.continuous = false
    recognition.onresult = (event: any) => {
      const transcript = Array.from(event.results).map((result: any) => result[0].transcript).join(' ').trim()
      if (transcript) {
        transcriptReadyRef.current = true
        setHeard(transcript)
        onTranscript(transcript)
        document.getElementById('chat-input')?.focus()
      }
      setStatus(event.results[event.results.length - 1].isFinal ? 'Transcript ready. Edit the message, then press Send.' : 'Listening…')
    }
    recognition.onerror = (event: { error?: string }) => {
      setListening(false)
      const messages: Record<string, string> = {
        'not-allowed': 'Microphone blocked. Allow access in your browser site settings, then try again.',
        'service-not-allowed': 'Speech service blocked in this browser. Please type your message.',
        'audio-capture': 'No microphone was found. Please check your device or type instead.',
        'network': 'Speech recognition needs a network connection. Please type your message.',
        'no-speech': 'No words were captured. Click Speak and try again.',
      }
      setStatus(messages[event.error || ''] || 'Voice input stopped. Please try again or type your message.')
    }
    recognition.onend = () => { setListening(false); recognitionRef.current = null; setStatus(previous => previous.startsWith('Listening') ? (transcriptReadyRef.current ? 'Transcript ready. Edit the message, then press Send.' : 'No words were captured. Click Speak and try again.') : previous) }
    try { transcriptReadyRef.current = false; setHeard(''); recognition.start(); setListening(true); setStatus('Listening. Speak now.') }
    catch { setListening(false); setStatus('Voice could not start. Please try again or type your message.') }
  }
  return <div className="bonus-controls chat-voice">
    <select aria-label="Voice language" value={language} onChange={e => setLanguage(e.target.value)}><option value="en-IN">English / Hinglish</option><option value="hi-IN">Hindi</option></select>
    <button type="button" className={`voice-button ${listening ? 'listening' : ''}`} onClick={listen} aria-label="Speak your order"><Mic size={15}/> {listening ? 'Stop' : 'Speak to draft'}</button>
    <button type="button" onClick={() => setSpeak(!speak)} aria-label="Read Genie replies aloud"><Volume2 size={15}/> Read replies {speak ? 'on' : 'off'}</button>
    <small role="status">{status || 'To dictate, click Speak to draft. Read replies only controls audio playback.'}{heard && <span className="voice-heard"> Heard: “{heard}”</span>}</small>
  </div>
}

export function BonusPanel({ token, restaurants, onCartChange, onOpenRestaurant }: { token: string; restaurants: Restaurant[]; onCartChange: () => void; onOpenRestaurant: (id: string) => void }) {
  const initialCode = new URLSearchParams(location.search).get('group') || ''
  const [code, setCode] = useState(initialCode)
  const [group, setGroup] = useState<Group | null>(null)
  const [owner, setOwner] = useState(false)
  const [menu, setMenu] = useState<Dish[]>([])
  const [name, setName] = useState('')
  const [dishId, setDishId] = useState('')
  const [message, setMessage] = useState('')
  const [restaurantId, setRestaurantId] = useState('')
  const [weather, setWeather] = useState<{ available: boolean; moment?: string; suggestions?: { restaurant_id: string; dish: Dish }[] } | null>(null)
  useEffect(() => { api('/api/recommendations/weather', token).then(setWeather).catch(() => setWeather({ available: false })) }, [token])
  useEffect(() => { if (code) api(`/api/groups/${code}`, token).then(data => { setGroup(data); setOwner(data.is_owner) }).catch(e => setMessage(e.message)) }, [code, token])
  useEffect(() => { if (group?.restaurant_id) api(`/api/restaurants/${group.restaurant_id}/menu`, token).then(data => setMenu(data.dishes.filter((d: Dish) => d.safe_for_profile))).catch(() => setMenu([])) }, [group?.restaurant_id, token])
  async function refreshGroup() {
    try { const data = await api(`/api/groups/${code}`, token); setGroup(data); setOwner(data.is_owner); setMessage('Shared order updated.') }
    catch (error) { setMessage((error as Error).message) }
  }
  async function copyLink() {
    try { await navigator.clipboard.writeText(`${location.origin}/?group=${code}`); setMessage('Invite copied. Send it to friends; they can sign in and add dishes.') }
    catch { setMessage('Select the link in the box and copy it to share.') }
  }
  async function create() {
    try {
      const data = await api('/api/groups', token, 'POST', { restaurant_id: restaurantId })
      setGroup(data); setCode(data.invite_code); setOwner(true)
      history.replaceState(null, '', `?group=${data.invite_code}`)
      const link = `${location.origin}/?group=${data.invite_code}`
      try { await navigator.clipboard.writeText(link); setMessage('Invite link copied. Share it with friends.') }
      catch { setMessage('Copy the invite link shown below and share it.') }
    } catch (error) { setMessage((error as Error).message) }
  }
  async function add() {
    try {
      setGroup(await api(`/api/groups/${code}/items`, token, 'POST', { guest_name: name || 'Guest', dish_id: dishId, quantity: 1 }))
      setMessage('Added to shared order.')
    } catch (error) { setMessage((error as Error).message) }
  }
  async function checkout() {
    try { await api(`/api/groups/${code}/checkout`, token, 'POST'); setGroup(current => current ? { ...current, status: 'CHECKOUT' } : current); setMessage('Items moved to your cart. Review and confirm before ordering.'); onCartChange() }
    catch (error) { setMessage((error as Error).message) }
  }
  return <div className="bonus-panel">
    <div className="bonus-weather"><CloudSun size={17}/>{weather?.available ? <><span>{weather.moment}</span>{weather.suggestions?.slice(0, 2).map(x => <button key={x.dish.id} className="weather-pick" onClick={() => onOpenRestaurant(x.restaurant_id)}>{x.dish.name}</button>)}</> : <span>Time-of-day picks are ready above. Weather picks appear when available.</span>}</div>
    <div className="bonus-group"><Users size={18}/><strong>Group order</strong><small className="group-help">Share one restaurant link. Friends add safe dishes; only the owner pays. Refresh shows their latest choices.</small>
      {!group && <><select aria-label="Group restaurant" value={restaurantId} onChange={e => setRestaurantId(e.target.value)}><option value="">Choose restaurant</option>{restaurants.map(r => <option key={r.id} value={r.id}>{r.name}</option>)}</select><button disabled={!restaurantId} onClick={create}>Create invite link</button></>}
      {group && <><span>₹{group.total} · {group.items.length} selections</span><input aria-label="Share link" readOnly value={`${location.origin}/?group=${code}`} onClick={e => e.currentTarget.select()}/><button onClick={copyLink}>Copy invite</button>{group.status === 'OPEN' && <button onClick={refreshGroup}>Refresh choices</button>}
        {group.status === 'OPEN' && <div className="bonus-group-form"><input placeholder="Your name" value={name} onChange={e => setName(e.target.value)}/><select aria-label="Dish" value={dishId} onChange={e => setDishId(e.target.value)}><option value="">Choose a safe dish</option>{menu.map(d => <option key={d.id} value={d.id}>{d.name} · ₹{d.price}</option>)}</select><button disabled={!dishId} onClick={add}>Add</button></div>}
        <div>{group.items.map((item, i) => <small key={i}>{item.guest_name}: {item.quantity} × {item.name}</small>)}</div>
        {owner && group.status === 'OPEN' && <button onClick={checkout}>Move group items to my cart</button>}{group.status !== 'OPEN' && <small>Group is closed for new items. The owner reviews the cart and places the order.</small>}</>}
      {message && <small role="status">{message}</small>}
    </div>
  </div>
}
