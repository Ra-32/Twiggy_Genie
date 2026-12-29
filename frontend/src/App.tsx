import { useCallback, useEffect, useState } from 'react'
import { ArrowRight, Check, Clock3, Heart, MapPin, Minus, Plus, Search, Send, ShoppingBag, Sparkles, Star, UtensilsCrossed, X } from 'lucide-react'
import { BonusPanel, VoiceControls } from './Bonuses'
import { ProfileDialog, OrderReceipt, cities, type Profile, type Order } from './DashboardExtras'

const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
type Restaurant = { id: string; name: string; city: string; cuisine: string; rating: number; min_price: number; min_delivery_eta_minutes: number; matching_dishes: number; description: string }
type Dish = { id: string; name: string; price: number; veg_type: string; spice_level: number; rating: number; safe_for_profile: boolean; delivery_eta_minutes: number; allergens: string[] }
type CartItem = { dish_id: string; name: string; quantity: number; unit_price: number; line_total: number }
type Cart = { restaurant_id: string | null; restaurant_name: string | null; items: CartItem[]; total: number; delivery_eta_minutes: number | null; budget: number }
type Message = { role: 'user' | 'assistant'; text: string; trace?: { name: string; result?: unknown }[] }
type Preview = Cart & { confirmation_id: string | null; requires_extra_approval: boolean }
type TimePick = { moment: string; city: string; suggestions: { restaurant_id: string; restaurant_name: string; cuisine: string; dish: Dish; delivery_eta_minutes: number }[] }
type UsualPick = { restaurant_id: string; restaurant_name: string; dish: Dish; times_ordered: number }
const initialCart: Cart = { restaurant_id: null, restaurant_name: null, items: [], total: 0, delivery_eta_minutes: null, budget: 500 }

async function request<T>(path: string, token: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(API + path, { ...options, headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...options.headers } })
  const value = await response.json()
  if (!response.ok) throw new Error(value.detail || value.error || 'Something went wrong')
  return value as T
}

function App() {
  const [token, setToken] = useState(localStorage.getItem('twiggy_token') || '')
  const [profile, setProfile] = useState<Profile | null>(null)
  const [restaurants, setRestaurants] = useState<Restaurant[]>([])
  const [searchResults, setSearchResults] = useState<Restaurant[]>([])
  const [cart, setCart] = useState<Cart>(initialCart)
  const [selected, setSelected] = useState<Restaurant | null>(null)
  const [dishes, setDishes] = useState<Dish[]>([])
  const [query, setQuery] = useState('')
  const [cuisine, setCuisine] = useState('All cuisines')
  const [maxPrice, setMaxPrice] = useState('')
  const [minRating, setMinRating] = useState('')
  const [maxEta, setMaxEta] = useState('')
  const [vegOnly, setVegOnly] = useState(false)
  const [messages, setMessages] = useState<Message[]>([{ role: 'assistant', text: 'Hi, I’m Genie. Tell me what you’re craving, your budget, or how soon you need it.' }])
  const [chatInput, setChatInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [preview, setPreview] = useState<Preview | null>(null)
  const [orderId, setOrderId] = useState('')
  const [orderStatus, setOrderStatus] = useState('')
  const [orders, setOrders] = useState<Order[]>([])
  const [activeOrder, setActiveOrder] = useState<Order | null>(null)
  const [profileOpen, setProfileOpen] = useState(false)
  const [receiptOpen, setReceiptOpen] = useState(false)
  const [timePicks, setTimePicks] = useState<TimePick | null>(null)
  const [usual, setUsual] = useState<UsualPick | null>(null)

  const refresh = useCallback(async () => {
    if (!token) return
    try {
      const [p, r, c, picks, recent, favorite] = await Promise.all([
        request<Profile>('/api/profile', token),
        request<Restaurant[]>('/api/restaurants', token),
        request<Cart>('/api/cart', token),
        request<TimePick>('/api/recommendations/time-of-day', token),
        request<Order[]>('/api/orders', token),
        request<{ suggestion: UsualPick | null }>('/api/recommendations/usual', token),
      ])
      setProfile(p); setRestaurants(r); setSearchResults(r); setCart(c); setTimePicks(picks); setUsual(favorite.suggestion)
      setOrders(recent)
      if (recent.length) { setActiveOrder(recent[0]); setOrderId(recent[0].order_id); setOrderStatus(recent[0].status) }
    } catch (error) { setNotice((error as Error).message) }
  }, [token])
  useEffect(() => { void refresh() }, [refresh])
  useEffect(() => {
    if (!token || !profile) return
    let cancelled = false
    const timer = window.setTimeout(async () => {
      const params = new URLSearchParams()
      if (query.trim()) params.set('query', query.trim())
      if (cuisine !== 'All cuisines') params.set('cuisine', cuisine)
      if (maxPrice) params.set('max_price', maxPrice)
      if (minRating) params.set('min_rating', minRating)
      if (maxEta) params.set('max_eta_minutes', maxEta)
      if (vegOnly) params.set('veg_only', 'true')
      try { const rows = await request<Restaurant[]>(`/api/restaurants?${params}`, token); if (!cancelled) setSearchResults(rows) }
      catch (problem) { if (!cancelled) setNotice((problem as Error).message) }
    }, 220)
    return () => { cancelled = true; window.clearTimeout(timer) }
  }, [token, profile?.city, profile?.diet, profile?.budget, profile?.allergens, query, cuisine, maxPrice, minRating, maxEta, vegOnly])
  useEffect(() => {
    if (!orderId || !token) return
    const timer = window.setInterval(async () => {
      try { const order = await request<Order>(`/api/orders/${orderId}`, token); setOrderStatus(order.status); setActiveOrder(order) } catch { /* keep last known state */ }
    }, 10000)
    return () => window.clearInterval(timer)
  }, [orderId, token])
  useEffect(() => {
    if (!orderId || !token) return
    const controller = new AbortController()
    async function connect() {
      try {
        const response = await fetch(`${API}/api/orders/${orderId}/events`, { headers: { Authorization: `Bearer ${token}` }, signal: controller.signal })
        if (!response.ok || !response.body) return
        const reader = response.body.getReader(); const decoder = new TextDecoder()
        let buffer = ''; let previous: string | null = null
        while (true) {
          const { value, done } = await reader.read(); if (done) break
          buffer += decoder.decode(value, { stream: true })
          const chunks = buffer.split('\n\n'); buffer = chunks.pop() || ''
          for (const chunk of chunks) {
            if (!chunk.startsWith('event: status')) continue
            const line = chunk.match(/^data: (.+)$/m)?.[1]; if (!line) continue
            const update = JSON.parse(line) as Order
            if (previous && previous !== update.status) setMessages(current => [...current, { role: 'assistant', text: `Order update: ${update.status.replaceAll('_', ' ').toLowerCase()}. Open your bill to see the latest stage.` }])
            previous = update.status; setActiveOrder(update); setOrderStatus(update.status)
            setOrders(current => current.map(x => x.order_id === update.order_id ? update : x))
          }
        }
      } catch { /* the existing 10-second poll remains as a fallback */ }
    }
    void connect()
    return () => controller.abort()
  }, [orderId, token])

  async function openRestaurant(r: Restaurant) {
    setSelected(r); setDishes([])
    try { const menu = await request<{ dishes: Dish[] }>(`/api/restaurants/${r.id}/menu`, token); setDishes(menu.dishes) }
    catch (error) { setNotice((error as Error).message) }
  }
  async function changeItem(id: string, quantity: number) {
    try { setCart(await request<Cart>('/api/cart/items', token, { method: 'PUT', body: JSON.stringify({ dish_id: id, quantity }) })); setPreview(null); setNotice('') }
    catch (error) { setNotice((error as Error).message) }
  }
  async function createPreview(highValue = false) {
    try {
      const p = await request<Preview>('/api/orders/preview', token, { method: 'POST', body: JSON.stringify({ high_value_approved: highValue }) })
      setPreview(p); setNotice('')
    } catch (error) { setNotice((error as Error).message) }
  }
  async function placeOrder() {
    if (!preview?.confirmation_id) return
    try {
      const result = await request<{ order_id: string; status: string }>('/api/orders', token, { method: 'POST', body: JSON.stringify({ confirmation_id: preview.confirmation_id }) })
      setOrderId(result.order_id); setOrderStatus(result.status); setPreview(null); setReceiptOpen(true); await refresh()
    } catch (error) { setNotice((error as Error).message); setPreview(null) }
  }
  async function saveProfile(next: Omit<Profile, 'id' | 'email'>) {
    const previous = profile
    const saved = await request<Profile>('/api/profile', token, { method: 'PUT', body: JSON.stringify(next) })
    setProfile(saved); setSelected(null); setPreview(null)
    if (previous && (previous.city !== saved.city || previous.diet !== saved.diet || previous.allergens.join(',') !== saved.allergens.join(','))) setNotice('Preferences saved. Your previous cart was cleared for safety.')
    await refresh()
  }
  async function changeCity(city: string) {
    if (!profile || city === profile.city) return
    try { await saveProfile({ city, diet: profile.diet, allergens: profile.allergens, budget: profile.budget, address: profile.address || null, lat: null, lng: null }) }
    catch (problem) { setNotice((problem as Error).message) }
  }
  async function cancelOrder() {
    if (!activeOrder) return
    const cancelled = await request<Order>(`/api/orders/${activeOrder.order_id}/cancel`, token, { method: 'POST' })
    setActiveOrder(cancelled); setOrderStatus(cancelled.status)
    setOrders(current => current.map(x => x.order_id === cancelled.order_id ? cancelled : x))
  }
  async function sendChat(text = chatInput) {
    if (!text.trim() || busy) return
    setBusy(true); setChatInput('')
    setMessages(current => [...current, { role: 'user', text }, { role: 'assistant', text: 'Thinking…', trace: [] }])
    try {
      const response = await fetch(API + '/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify({ message: text }) })
      if (!response.ok || !response.body) throw new Error('Chat is unavailable')
      const reader = response.body.getReader(); const decoder = new TextDecoder(); let buffer = ''
      while (true) {
        const { value, done } = await reader.read(); if (done) break
        buffer += decoder.decode(value, { stream: true })
        const events = buffer.split('\n\n'); buffer = events.pop() || ''
        for (const chunk of events) {
          const event = chunk.match(/^event: (.+)$/m)?.[1]
          const dataLine = chunk.match(/^data: (.+)$/m)?.[1]
          if (!dataLine) continue
          const data = JSON.parse(dataLine)
          if (event === 'message') setMessages(current => current.map((m, i) => i === current.length - 1 ? { ...m, text: data.text } : m))
          if (event === 'tool') setMessages(current => current.map((m, i) => i === current.length - 1 ? { ...m, trace: [...(m.trace || []), data] } : m))
          if (event === 'cart') setCart(data)
          if (event === 'order') {
            const placed = data as Order
            setActiveOrder(placed); setOrderId(placed.order_id); setOrderStatus(placed.status)
            setOrders(current => [placed, ...current.filter(x => x.order_id !== placed.order_id)])
          }
          if (event === 'preview') setPreview(data)
          if (event === 'error') setMessages(current => current.map((m, i) => i === current.length - 1 ? { ...m, text: data.detail } : m))
        }
      }
    } catch (error) { setMessages(current => current.map((m, i) => i === current.length - 1 ? { ...m, text: (error as Error).message } : m)) }
    finally { setBusy(false) }
  }
  function signOut() { localStorage.removeItem('twiggy_token'); setToken(''); setProfile(null); setRestaurants([]); setCart(initialCart); setOrders([]); setActiveOrder(null); setOrderId('') }

  if (!token) return <Welcome onToken={value => { localStorage.setItem('twiggy_token', value); setToken(value) }} />
  const cuisines = ['All cuisines', ...new Set(restaurants.map(r => r.cuisine))]
  const shown = searchResults
  return <div className="app-shell">
    <header className="topbar">
      <div className="brand"><span className="brand-mark"><UtensilsCrossed size={21} strokeWidth={2.7} /></span><span>Twiggy<span className="brand-light">Genie</span></span></div>
      <label className="top-location"><MapPin size={16} /><span>Delivering in</span><select aria-label="Delivery city" value={profile?.city || ''} onChange={e => void changeCity(e.target.value)}>{cities.map(city => <option key={city}>{city}</option>)}</select></label>
      <div className="top-actions"><button className="diet-pill" onClick={() => setProfileOpen(true)} aria-label="Edit food preference"><span className="diet-dot" />{profile?.diet}</button><button className="avatar" onClick={() => setProfileOpen(true)} aria-label="Open your profile">{profile?.email?.[0]?.toUpperCase() || 'T'}</button><button className="text-button" onClick={signOut}>Sign out</button></div>
    </header>

    <main className="workspace">
      <div className="bonus-strip">{profile && <BonusPanel token={token} restaurants={restaurants} onOpenRestaurant={id => { const r = restaurants.find(x => x.id === id); if (r) void openRestaurant(r) }} onCartChange={() => { setPreview(null); void refresh() }}/>}</div>
      <section className="discovery">
        <div className="hero"><div className="hero-copy"><span className="eyebrow">YOUR TABLE IS READY</span><h1>Good food.<br /><em>Great instinct.</em></h1><p>Discover a new favourite, or tell Genie exactly what you’re in the mood for.</p><button className="hero-link" onClick={() => document.getElementById('chat-input')?.focus()}>Ask Genie <ArrowRight size={17} /></button></div><img src="/hero-dosa.png" alt="Masala dosa with chutneys" /></div>
        {timePicks?.suggestions.length ? <div className="moment-row"><div className="moment-title"><span className="eyebrow dark">A LITTLE RIGHT NOW</span><strong>{timePicks.moment} in {timePicks.city}</strong></div><div className="moment-picks">{timePicks.suggestions.slice(0, 3).map(p => <button key={p.dish.id} onClick={() => { const r = restaurants.find(x => x.id === p.restaurant_id); if (r) void openRestaurant(r) }}><span>{p.restaurant_name}</span><strong>{p.dish.name}</strong><small>₹{p.dish.price} · {p.delivery_eta_minutes} min</small></button>)}</div></div> : null}
        {usual && <button className="usual-card" onClick={() => { const r = restaurants.find(x => x.id === usual.restaurant_id); if (r) void openRestaurant(r) }}><Heart size={17}/><span><small>YOUR USUAL · ORDERED {usual.times_ordered}×</small><strong>{usual.dish.name} from {usual.restaurant_name}</strong></span><ArrowRight size={16}/></button>}
        <div className="section-heading"><div><span className="eyebrow dark">NEAR YOU</span><h2>Explore restaurants</h2></div><span className="result-count">{shown.length} places</span></div>
        <div className="searchbox"><Search size={18} /><input aria-label="Search restaurants" placeholder="Search restaurants or cuisines" value={query} onChange={e => setQuery(e.target.value)} /></div>
        <div className="chips">{cuisines.map(c => <button key={c} className={`chip ${c === cuisine ? 'active' : ''}`} onClick={() => setCuisine(c)}>{c}</button>)}</div>
        <div className="food-filters"><label>Price up to ₹<input aria-label="Maximum dish price" type="number" min="1" placeholder="Any" value={maxPrice} onChange={e => setMaxPrice(e.target.value)}/></label><label>Rating at least<select aria-label="Minimum restaurant rating" value={minRating} onChange={e => setMinRating(e.target.value)}><option value="">Any</option><option value="4">4.0+</option><option value="4.5">4.5+</option></select></label><label>Within<select aria-label="Maximum delivery time" value={maxEta} onChange={e => setMaxEta(e.target.value)}><option value="">Any time</option><option value="30">30 min</option><option value="45">45 min</option><option value="60">60 min</option></select></label><label className="veg-filter"><input type="checkbox" checked={vegOnly} onChange={e => setVegOnly(e.target.checked)}/> Veg dishes</label></div>
        <div className="restaurant-grid">{shown.map((r, i) => <button className="restaurant-card" key={r.id} onClick={() => openRestaurant(r)}><div className={`restaurant-art art-${i % 5}`}><span>{r.cuisine === 'Desserts' ? '✦' : r.cuisine === 'Chinese' ? '◉' : r.cuisine === 'Biryani' ? '♨' : '◌'}</span><small>{r.cuisine}</small></div><div className="card-content"><div className="card-title-row"><h3>{r.name}</h3><span className="rating"><Star size={13} fill="currentColor" />{r.rating.toFixed(1)}</span></div><p>{r.cuisine} · {r.matching_dishes} choices for you</p><div className="card-meta"><span><Clock3 size={14} /> {r.min_delivery_eta_minutes} min</span><span>From ₹{r.min_price}</span></div></div></button>)}</div>
        {!shown.length && <div className="empty-state">No matches here. Try another cuisine or search.</div>}
      </section>

      <section className="chat-panel"><div className="panel-head"><div className="genie-orb"><Sparkles size={20} /></div><div><h2>Genie</h2><p>Your personal food guide</p></div><span className="online"><span />Online</span></div><div className="chat-body"><div className="chat-date">TODAY</div>{messages.map((m, i) => <div className={`chat-row ${m.role}`} key={i}>{m.role === 'assistant' && <div className="mini-orb"><Sparkles size={13} /></div>}<div className="chat-content"><div className="bubble">{m.text}</div>{!!m.trace?.length && <div className="trace">{m.trace.map((t, j) => <div key={j}><Check size={13} /> {t.name.replaceAll('_', ' ')}</div>)}</div>}</div></div>)}{busy && <div className="chat-loading">Genie is working on it…</div>}</div><div className="chat-footer"><div className="suggestions">{['Spicy under ₹300', 'A Jain lunch', 'My cart'].map(x => <button key={x} onClick={() => sendChat(x)}>{x}</button>)}</div><VoiceControls onTranscript={setChatInput} latestReply={messages.filter(m => m.role === "assistant").at(-1)?.text || ""}/><form onSubmit={e => { e.preventDefault(); void sendChat() }} className="chat-form"><input id="chat-input" placeholder="Ask for anything delicious…" value={chatInput} onChange={e => setChatInput(e.target.value)} /><button aria-label="Send message" disabled={busy}><Send size={18} /></button></form><span className="chat-note">Genie always asks before placing your order.</span></div></section>

      <aside className="cart-panel"><div className="cart-head"><div><span className="eyebrow dark">YOUR SELECTION</span><h2>Your cart <span>{cart.items.reduce((n, x) => n + x.quantity, 0)}</span></h2></div><ShoppingBag size={23} /></div>{cart.items.length ? <><p className="cart-restaurant">From {cart.restaurant_name}</p><div className="cart-items">{cart.items.map(item => <div className="cart-line" key={item.dish_id}><div className="item-icon">✦</div><div className="item-info"><strong>{item.name}</strong><span>₹{item.unit_price} each</span><div className="qty"><button aria-label="Decrease" onClick={() => changeItem(item.dish_id, item.quantity - 1)}><Minus size={14} /></button><span>{item.quantity}</span><button aria-label="Increase" onClick={() => changeItem(item.dish_id, item.quantity + 1)}><Plus size={14} /></button></div></div><strong className="line-total">₹{item.line_total}</strong></div>)}</div><div className="cart-bottom"><div className="eta"><Clock3 size={17} /><span>Estimated delivery</span><strong>{cart.delivery_eta_minutes} min</strong></div><div className="total"><span>Total</span><strong>₹{cart.total}</strong></div><button className="primary-button" onClick={() => createPreview()}>Review order <ArrowRight size={18} /></button><p className="cart-footnote">You’ll confirm before we place it.</p></div></> : <div className="cart-empty"><div className="empty-icon"><ShoppingBag size={32} /></div><h3>Nothing in your cart yet</h3><p>Explore restaurants or ask Genie to find the perfect bite.</p></div>}{activeOrder && <button className="order-card order-card-button" onClick={() => setReceiptOpen(true)}><Check size={18} /><span><strong>Track order & view bill</strong><span>{orderStatus.replaceAll("_", " ")}</span><small>#{activeOrder.order_id.slice(0, 8)}</small></span></button>}</aside>
    </main>

    {selected && <div className="modal-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) setSelected(null) }}><div className="menu-drawer"><div className="drawer-head"><div><span className="eyebrow dark">THE MENU</span><h2>{selected.name}</h2><p>{selected.cuisine} · {selected.rating} ★</p></div><button className="icon-button" onClick={() => setSelected(null)}><X size={20} /></button></div><div className="menu-list">{dishes.map(d => <div className={`dish-row ${!d.safe_for_profile ? 'unsafe' : ''}`} key={d.id}><div className="veg-mark">{d.veg_type === 'veg' ? '●' : '▲'}</div><div className="dish-info"><h3>{d.name}</h3><p>{d.spice_level >= 4 ? '🌶 Spicy · ' : ''}{d.delivery_eta_minutes} min · {d.rating.toFixed(1)} ★</p>{!d.safe_for_profile && <small>Doesn’t match your diet or allergens</small>}</div><strong>₹{d.price}</strong><button disabled={!d.safe_for_profile} onClick={() => changeItem(d.id, (cart.items.find(x => x.dish_id === d.id)?.quantity || 0) + 1)}>Add <Plus size={14} /></button></div>)}</div></div></div>}
    {preview && <div className="modal-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) setPreview(null) }}><div className="confirm-modal"><button className="icon-button close" onClick={() => setPreview(null)}><X size={20} /></button><div className="confirm-icon"><ShoppingBag size={25} /></div><span className="eyebrow dark">ONE LAST LOOK</span><h2>Ready to enjoy?</h2><p>{preview.items.map(x => `${x.quantity} × ${x.name}`).join(', ')}</p><div className="confirm-summary"><span>Total</span><strong>₹{preview.total}</strong><span>Delivery estimate</span><strong>{preview.delivery_eta_minutes} min</strong></div>{preview.requires_extra_approval ? <><p className="warning">This order exceeds ₹2,000. Please confirm the larger amount before continuing.</p><button className="primary-button" onClick={() => createPreview(true)}>I approve ₹{preview.total}</button></> : <button className="primary-button" onClick={placeOrder}>Yes, place order <ArrowRight size={18} /></button>}<button className="quiet-button" onClick={() => setPreview(null)}>Keep browsing</button></div></div>}
    {profileOpen && profile && <ProfileDialog profile={profile} orders={orders} onOpenOrder={item => { setActiveOrder(item); setOrderId(item.order_id); setProfileOpen(false); setReceiptOpen(true) }} onClose={() => setProfileOpen(false)} onSave={saveProfile} />}{receiptOpen && activeOrder && <OrderReceipt order={activeOrder} onClose={() => setReceiptOpen(false)} onCancel={cancelOrder} />}{notice && <div className="toast"><span>{notice}</span><button onClick={() => setNotice('')}><X size={16} /></button></div>}
  </div>
}

function Welcome({ onToken }: { onToken: (token: string) => void }) {
  const [mode, setMode] = useState<'signup' | 'login' | 'demo'>('demo')
  const [email, setEmail] = useState(''); const [password, setPassword] = useState('')
  const [city, setCity] = useState('Bengaluru'); const [diet, setDiet] = useState('veg')
  const [allergens, setAllergens] = useState(''); const [budget, setBudget] = useState(500)
  const [error, setError] = useState(''); const [busy, setBusy] = useState(false)
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setError(''); setBusy(true)
    try {
      let apiReady = false
      for (let attempt = 0; attempt < 10; attempt++) {
        try {
          const health = await fetch(`${API}/api/health`, { signal: AbortSignal.timeout(6000) })
          if (health.ok) { apiReady = true; break }
        } catch { /* The hosted API may still be starting. */ }
        if (attempt < 9) await new Promise(resolve => window.setTimeout(resolve, 2000))
      }
      if (!apiReady) throw new Error('Twiggy is still starting. Please try again shortly.')
      const body = mode === 'login' ? { email, password } : { email, password, city, diet, allergens: allergens.split(',').map(x => x.trim().toLowerCase()).filter(Boolean), budget }
      const path = mode === 'login' ? '/api/auth/login' : mode === 'signup' ? '/api/auth/signup' : '/api/eval/token'
      const result = await request<{ token: string }>(path, '', { method: 'POST', body: JSON.stringify(body) })
      onToken(result.token)
    } catch (err) { setError(err instanceof TypeError ? 'Cannot reach Twiggy right now. Please try again shortly.' : (err as Error).message) } finally { setBusy(false) }
  }
  return <div className="welcome"><div className="welcome-left"><div className="brand"><span className="brand-mark"><UtensilsCrossed size={21} /></span><span>Twiggy<span className="brand-light">Genie</span></span></div><div className="welcome-copy"><span className="eyebrow">FOOD, FOUND YOUR WAY</span><h1>Every craving<br />has a <em>good answer.</em></h1><p>Discover food that fits your taste, budget and day. Genie takes care of the details, you enjoy the meal.</p><div className="welcome-points"><span><Check size={15} /> Your diet comes first</span><span><Check size={15} /> Clear prices & delivery times</span><span><Check size={15} /> Your final say, always</span></div></div><img src="/hero-dosa.png" alt="Masala dosa and chutneys" /></div><div className="welcome-right"><div className="welcome-card"><span className="eyebrow dark">LET’S GET STARTED</span><h2>What sounds good today?</h2><p>Set your preferences once. We’ll help with the rest.</p><div className="auth-tabs">{(['demo', 'signup', 'login'] as const).map(x => <button key={x} className={mode === x ? 'active' : ''} onClick={() => setMode(x)}>{x === 'demo' ? 'Explore' : x === 'signup' ? 'Sign up' : 'Log in'}</button>)}</div><form onSubmit={submit}>{mode !== 'login' && <><label>City<select value={city} onChange={e => setCity(e.target.value)}>{cities.map(x => <option key={x}>{x}</option>)}</select></label><label>Food preference<select value={diet} onChange={e => setDiet(e.target.value)}><option value="veg">Vegetarian</option><option value="jain">Jain</option><option value="eggetarian">Eggetarian</option><option value="nonveg">Non vegetarian</option></select></label><label>Allergies <small>(comma separated)</small><input placeholder="e.g. peanut, dairy" value={allergens} onChange={e => setAllergens(e.target.value)} /></label><label>Budget per order<input type="number" min="1" value={budget} onChange={e => setBudget(Number(e.target.value))} /></label></>}{mode !== 'demo' && <><label>Email<input type="email" required value={email} onChange={e => setEmail(e.target.value)} /></label><label>Password<input type="password" required minLength={mode === 'signup' ? 8 : undefined} value={password} onChange={e => setPassword(e.target.value)} /></label></>}{error && <div className="form-error">{error}</div>}<button className="primary-button" disabled={busy}>{busy ? 'Just a moment…' : mode === 'login' ? 'Log in' : 'Continue to Twiggy'} <ArrowRight size={18} /></button></form><small className="welcome-note">{mode === 'demo' ? 'Explore creates a fresh local test profile.' : 'Your preferences are used to keep suggestions safe.'}</small></div></div></div>
}

export default App
