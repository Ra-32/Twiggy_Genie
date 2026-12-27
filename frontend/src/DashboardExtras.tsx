import { useEffect, useState } from 'react'
import { Check, MapPin, ReceiptText, X } from 'lucide-react'

export type Profile = { id: string; email?: string | null; city: string; diet: string; allergens: string[]; budget: number; address?: string | null; lat?: number | null; lng?: number | null }
export type Order = { order_id: string; restaurant_name: string; created_at: string; status: string; total: number; items: { dish_id: string; name: string; price: number; quantity: number }[]; history: { status: string; at: string }[] }
export const cities = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune']
const statuses = ['PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED']

export function ProfileDialog({ profile, orders, onOpenOrder, onClose, onSave }: { profile: Profile; orders: Order[]; onOpenOrder: (order: Order) => void; onClose: () => void; onSave: (next: Omit<Profile, 'id' | 'email'>) => Promise<void> }) {
  const [city, setCity] = useState(profile.city)
  const [diet, setDiet] = useState(profile.diet)
  const [address, setAddress] = useState(profile.address || '')
  const [allergens, setAllergens] = useState(profile.allergens.join(', '))
  const [budget, setBudget] = useState(profile.budget)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => { setCity(profile.city); setDiet(profile.diet); setAddress(profile.address || ''); setAllergens(profile.allergens.join(', ')); setBudget(profile.budget) }, [profile])
  async function submit(event: React.FormEvent) {
    event.preventDefault(); setSaving(true); setError('')
    try {
      await onSave({ city, diet, address: address.trim() || null, allergens: allergens.split(',').map(x => x.trim().toLowerCase()).filter(Boolean), budget, lat: city === profile.city ? profile.lat : null, lng: city === profile.city ? profile.lng : null })
      onClose()
    } catch (problem) { setError((problem as Error).message) }
    finally { setSaving(false) }
  }
  return <div className="modal-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) onClose() }}>
    <div className="profile-dialog" role="dialog" aria-modal="true" aria-label="Your profile">
      <div className="profile-dialog-head"><div><span className="eyebrow dark">YOUR PREFERENCES</span><h2>Make it yours.</h2><p>Genie uses these details for safer picks and delivery estimates.</p></div><button className="icon-button" aria-label="Close profile" onClick={onClose}><X size={20}/></button></div>
      <div className="profile-identity"><span className="profile-avatar">{profile.email?.[0]?.toUpperCase() || 'T'}</span><div><strong>{profile.email || 'Explore profile'}</strong><small>Your orders and cart stay private to this profile.</small></div></div>
      <form onSubmit={submit} className="profile-fields">
        <label>Delivery city<select value={city} onChange={e => setCity(e.target.value)}>{cities.map(x => <option key={x}>{x}</option>)}</select></label>
        <label>Delivery address<textarea rows={2} maxLength={500} placeholder="Apartment, street, landmark" value={address} onChange={e => setAddress(e.target.value)}/></label>
        <label>Food preference<select value={diet} onChange={e => setDiet(e.target.value)}><option value="veg">Vegetarian</option><option value="jain">Jain</option><option value="eggetarian">Eggetarian</option><option value="nonveg">Non vegetarian</option></select></label>
        <label>Allergens <small>Separate with commas</small><input value={allergens} placeholder="peanut, dairy" onChange={e => setAllergens(e.target.value)}/></label>
        <label>Default budget (₹)<input type="number" min="1" max="100000" value={budget} onChange={e => setBudget(Number(e.target.value))}/></label>
        <p className="profile-note"><MapPin size={15}/> Changing city, diet or allergens clears the current cart. Previous orders stay in your history.</p>
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="primary-button" disabled={saving}>{saving ? 'Saving…' : 'Save preferences'} <Check size={17}/></button>
      </form>
      <div className="profile-orders"><strong>Recent orders</strong>{orders.length ? orders.slice(0, 3).map(order => <button key={order.order_id} onClick={() => onOpenOrder(order)}><span>{order.restaurant_name}<small>{order.status.replaceAll('_', ' ')} · #{order.order_id.slice(0, 8)}</small></span><b>₹{order.total}</b></button>) : <small>No orders yet. Your receipts will appear here.</small>}</div>
    </div>
  </div>
}

export function OrderReceipt({ order, onClose, onCancel }: { order: Order; onClose: () => void; onCancel: () => Promise<void> }) {
  const [working, setWorking] = useState(false)
  const [error, setError] = useState('')
  const current = statuses.indexOf(order.status)
  async function cancel() { setWorking(true); setError(''); try { await onCancel() } catch (problem) { setError((problem as Error).message) } finally { setWorking(false) } }
  return <div className="modal-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) onClose() }}>
    <div className="receipt-dialog" role="dialog" aria-modal="true" aria-label="Order bill and tracking">
      <div className="receipt-head"><div className="receipt-icon"><ReceiptText size={22}/></div><div><span className="eyebrow dark">ORDER RECEIPT</span><h2>{order.restaurant_name}</h2><small>#{order.order_id.slice(0, 8)} · {new Date(order.created_at).toLocaleString('en-IN')}</small></div><button className="icon-button" aria-label="Close receipt" onClick={onClose}><X size={19}/></button></div>
      <div className="receipt-status"><strong>{order.status.replaceAll('_', ' ')}</strong><span>{order.status === 'CANCELLED' ? 'This order was cancelled.' : order.status === 'DELIVERED' ? 'Delivered. Enjoy your meal!' : 'Tracking refreshes every 10 seconds.'}</span></div>
      {order.status !== 'CANCELLED' && <div className="status-steps">{statuses.map((status, i) => <div key={status} className={i <= current ? 'reached' : ''}><span>{i <= current ? '✓' : i + 1}</span><small>{status.replaceAll('_', ' ')}</small></div>)}</div>}
      <div className="receipt-lines">{order.items.map(item => <div key={item.dish_id}><span>{item.quantity} × {item.name}<small>₹{item.price} each</small></span><strong>₹{item.quantity * item.price}</strong></div>)}</div>
      <div className="receipt-total"><span>Total paid</span><strong>₹{order.total}</strong></div>
      {error && <p className="form-error" role="alert">{error}</p>}
      {(order.status === 'PLACED' || order.status === 'ACCEPTED') && <button className="quiet-button receipt-cancel" onClick={cancel} disabled={working}>{working ? 'Cancelling…' : 'Cancel order'}</button>}
      <button className="quiet-button" onClick={onClose}>Close</button>
    </div>
  </div>
}
