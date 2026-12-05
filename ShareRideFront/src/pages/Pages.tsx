import { useState, type FormEvent, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Field } from './Auth'
import './Pages.css'

// Mock data. Replace with API calls (see docs/CONTRACTS.md).
const date = (iso: string) => new Date(iso).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' })
const time = (iso: string) => new Date(iso).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })
const total = (seats: number, price: number) => Math.round(seats * price * (seats >= 3 ? 0.9 : 1)) // 10% off for 3+ seats

function Head({ title, sub, action }: { title: string; sub: string; action?: ReactNode }) {
  return (
    <div className="page-head">
      <div><h1>{title}</h1><p>{sub}</p></div>
      {action}
    </div>
  )
}

function Tabs({ value, onChange }: { value: 'up' | 'past'; onChange: (v: 'up' | 'past') => void }) {
  return (
    <div className="tabs" role="tablist">
      <button role="tab" aria-selected={value === 'up'} onClick={() => onChange('up')}>Upcoming</button>
      <button role="tab" aria-selected={value === 'past'} onClick={() => onChange('past')}>Past</button>
    </div>
  )
}

function RouteRow({ origin, destination, departure }: { origin: string; destination: string; departure: string }) {
  return (
    <div className="route">
      <div className="stop"><strong>{time(departure)}</strong><span>{origin}</span></div>
      <div className="lane" aria-hidden="true" />
      <div className="stop end"><strong>{destination}</strong><span>Destination</span></div>
    </div>
  )
}

/* ---------- Offer a ride ---------- */
export function OfferRide() {
  const [f, setF] = useState({ origin: '', destination: '', day: '', at: '', seats: '3', price: '' })
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [sent, setSent] = useState(false)
  const set = (k: keyof typeof f) => (v: string) => setF({ ...f, [k]: v })
  const seats = Number(f.seats) || 0
  const price = Number(f.price) || 0

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const n: Record<string, string> = {}
    if (!f.origin.trim()) n.origin = 'Enter the departure city.'
    if (!f.destination.trim()) n.destination = 'Enter the destination city.'
    else if (f.destination.trim().toLowerCase() === f.origin.trim().toLowerCase()) n.destination = 'Destination must differ from departure.'
    if (!f.day) n.day = 'Choose a date.'
    if (!f.at) n.at = 'Choose a time.'
    if (seats < 1 || seats > 8) n.seats = 'Seats: 1 to 8.'
    if (price <= 0) n.price = 'Enter a price per seat.'
    setErrors(n)
    setSent(Object.keys(n).length === 0)
    // TODO: when valid, call the create-trip API here.
  }

  return (
    <main className="wrap page-body">
      <Head title="Offer a ride" sub="Tell passengers where you are going and split the cost of the road." />
      <div className="offer">
        <form className="card form-grid" onSubmit={submit} noValidate>
          {sent && <div className="notice wide">Ride is valid. The API is not connected yet.</div>}
          <Field id="origin" label="From" value={f.origin} onChange={set('origin')} error={errors.origin} hint="For example, Bishkek" />
          <Field id="destination" label="To" value={f.destination} onChange={set('destination')} error={errors.destination} hint="For example, Naryn" />
          <Field id="day" label="Date" type="date" value={f.day} onChange={set('day')} error={errors.day} />
          <Field id="at" label="Departure time" type="time" value={f.at} onChange={set('at')} error={errors.at} />
          <Field id="seats" label="Free seats" type="number" value={f.seats} onChange={set('seats')} error={errors.seats} />
          <Field id="price" label="Price per seat (сом)" type="number" value={f.price} onChange={set('price')} error={errors.price} />
          <button type="submit" className="btn btn-lane wide">Publish ride</button>
        </form>
        <aside className="card summary" aria-live="polite">
          <h2>Your ride</h2>
          <div className="route">
            <div className="stop"><strong>{f.at || '--:--'}</strong><span>{f.origin || 'From'}</span></div>
            <div className="lane" aria-hidden="true" />
            <div className="stop end"><strong>{f.destination || 'To'}</strong><span>Destination</span></div>
          </div>
          <div className="earn">
            <strong>{seats * price} сом</strong>
            <span>if all {seats} seats are booked. Passengers booking 3+ seats get 10% off.</span>
          </div>
        </aside>
      </div>
    </main>
  )
}

/* ---------- My trips (driver) ---------- */
type MyTrip = { id: number; origin: string; destination: string; departure: string; price: number; seats: number; booked: number; past: boolean }
const MY_TRIPS: MyTrip[] = [
  { id: 1, origin: 'Bishkek', destination: 'Karakol', departure: '2026-12-10T08:00', price: 900, seats: 4, booked: 2, past: false },
  { id: 2, origin: 'Bishkek', destination: 'Naryn', departure: '2026-12-14T14:30', price: 600, seats: 3, booked: 3, past: false },
  { id: 3, origin: 'Naryn', destination: 'Bishkek', departure: '2026-11-28T09:15', price: 600, seats: 3, booked: 3, past: true },
]

export function MyTrips() {
  const [tab, setTab] = useState<'up' | 'past'>('up')
  const [cancelled, setCancelled] = useState<number[]>([])
  const rows = MY_TRIPS.filter((t) => t.past === (tab === 'past'))
  return (
    <main className="wrap page-body">
      <Head title="My trips" sub="Rides you offer as a driver." action={<Link className="btn btn-lane" to="/trips/new">Offer a ride</Link>} />
      <Tabs value={tab} onChange={setTab} />
      <div className="trips">
        {rows.length === 0 && <div className="empty"><strong>No rides here yet</strong>Offer your first ride and passengers can book it.</div>}
        {rows.map((t) => {
          const off = cancelled.includes(t.id)
          const label = off ? 'Cancelled' : t.past ? 'Completed' : t.booked === t.seats ? 'Full' : 'Open'
          return (
            <article className="trip" key={t.id}>
              <div className="trip-when">{date(t.departure)}</div>
              <RouteRow origin={t.origin} destination={t.destination} departure={t.departure} />
              <div className="trip-meta">
                <span className={`badge ${off || t.past ? 'off' : label === 'Full' ? 'warn' : ''}`}>{label}</span>
                <div className="fill" aria-hidden="true"><i style={{ width: `${(t.booked / t.seats) * 100}%` }} /></div>
                <span className="rating">{t.booked} of {t.seats} seats booked</span>
              </div>
              <div className="trip-side">
                <div className="price">{t.price} сом <small>per seat</small></div>
                <div className="actions">
                  <Link className="btn btn-outline btn-sm" to={`/trips/${t.id}`}>View</Link>
                  {!t.past && !off && <button className="btn btn-danger btn-sm" onClick={() => setCancelled([...cancelled, t.id])}>Cancel ride</button>}
                </div>
              </div>
            </article>
          )
        })}
      </div>
    </main>
  )
}

/* ---------- My bookings (passenger) ---------- */
type Booking = { id: number; origin: string; destination: string; departure: string; driver: string; seats: number; price: number; past: boolean }
const BOOKINGS: Booking[] = [
  { id: 1, origin: 'Bishkek', destination: 'Naryn', departure: '2026-12-10T14:30', driver: 'Bakyt S.', seats: 3, price: 600, past: false },
  { id: 2, origin: 'Bishkek', destination: 'Osh', departure: '2026-12-20T06:00', driver: 'Nurlan K.', seats: 1, price: 1500, past: false },
  { id: 3, origin: 'Karakol', destination: 'Bishkek', departure: '2026-11-22T10:00', driver: 'Aigerim T.', seats: 2, price: 900, past: true },
]

export function MyBookings() {
  const [tab, setTab] = useState<'up' | 'past'>('up')
  const [cancelled, setCancelled] = useState<number[]>([])
  const rows = BOOKINGS.filter((b) => b.past === (tab === 'past'))
  return (
    <main className="wrap page-body">
      <Head title="My bookings" sub="Seats you booked as a passenger." action={<Link className="btn btn-lane" to="/">Find a ride</Link>} />
      <Tabs value={tab} onChange={setTab} />
      <div className="trips">
        {rows.length === 0 && <div className="empty"><strong>No bookings here yet</strong>Find a ride and book your first seat.</div>}
        {rows.map((b) => {
          const off = cancelled.includes(b.id)
          return (
            <article className="trip" key={b.id}>
              <div className="trip-when">{date(b.departure)}</div>
              <RouteRow origin={b.origin} destination={b.destination} departure={b.departure} />
              <div className="trip-meta">
                <span className="avatar" aria-hidden="true">{b.driver[0]}</span>
                <span className="driver">{b.driver}</span>
                <span className={`badge ${off || b.past ? 'off' : ''}`}>{off ? 'Cancelled' : b.past ? 'Completed' : 'Confirmed'}</span>
                <span className="rating">{b.seats} seat{b.seats > 1 ? 's' : ''}{b.seats >= 3 && ' (10% group discount)'}</span>
              </div>
              <div className="trip-side">
                <div className="price">{total(b.seats, b.price)} сом <small>total</small></div>
                <div className="actions">
                  {b.past && <button className="btn btn-outline btn-sm">Leave a review</button>}
                  {!b.past && !off && <button className="btn btn-danger btn-sm" onClick={() => setCancelled([...cancelled, b.id])}>Cancel booking</button>}
                </div>
              </div>
            </article>
          )
        })}
      </div>
    </main>
  )
}
