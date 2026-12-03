import { useState, type FormEvent } from 'react'
import './App.css'

// Mock data. Field names follow docs/CONTRACTS.md (trip: cities, departure, price per seat, seats).
type Trip = {
  id: number
  origin: string
  destination: string
  departure: string // ISO datetime
  pricePerSeat: number // som
  freeSeats: number
  driver: string
  rating: number | null
}

const TRIPS: Trip[] = [
  { id: 1, origin: 'Bishkek', destination: 'Karakol', departure: '2026-12-10T08:00', pricePerSeat: 900, freeSeats: 2, driver: 'Aigerim T.', rating: 4.9 },
  { id: 2, origin: 'Bishkek', destination: 'Naryn', departure: '2026-12-10T14:30', pricePerSeat: 600, freeSeats: 3, driver: 'Bakyt S.', rating: 4.7 },
  { id: 3, origin: 'Bishkek', destination: 'Osh', departure: '2026-12-11T06:00', pricePerSeat: 1500, freeSeats: 1, driver: 'Nurlan K.', rating: null },
  { id: 4, origin: 'Naryn', destination: 'Bishkek', departure: '2026-12-12T09:15', pricePerSeat: 600, freeSeats: 0, driver: 'Elena V.', rating: 4.8 },
]

const CITIES = ['Bishkek', 'Karakol', 'Naryn', 'Osh', 'Cholpon-Ata', 'Talas']

const POPULAR = [
  { from: 'Bishkek', to: 'Karakol', price: 900 },
  { from: 'Bishkek', to: 'Naryn', price: 600 },
  { from: 'Bishkek', to: 'Osh', price: 1500 },
  { from: 'Bishkek', to: 'Cholpon-Ata', price: 400 },
]

const fmtDate = (iso: string) =>
  new Date(iso).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' })
const fmtTime = (iso: string) =>
  new Date(iso).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })

// One rating partial, reused on cards, detail page and my trips (see plan: FE Phase 2).
function Rating({ value }: { value: number | null }) {
  return value === null ? (
    <span className="rating">New driver</span>
  ) : (
    <span className="rating">
      <b>★ {value.toFixed(1)}</b>
    </span>
  )
}

function TripCard({ trip }: { trip: Trip }) {
  const full = trip.freeSeats === 0
  const seatClass = full ? 'full' : trip.freeSeats <= 1 ? 'low' : ''
  return (
    <article className="trip">
      <div className="trip-when">{fmtDate(trip.departure)}</div>
      <div className="route">
        <div className="stop">
          <strong>{fmtTime(trip.departure)}</strong>
          <span>{trip.origin}</span>
        </div>
        <div className="lane" aria-hidden="true" />
        <div className="stop end">
          <strong>{trip.destination}</strong>
          <span>Destination</span>
        </div>
      </div>
      <div className="trip-meta">
        <span className="avatar" aria-hidden="true">{trip.driver[0]}</span>
        <span className="driver">{trip.driver}</span>
        <Rating value={trip.rating} />
        <span className={`seats ${seatClass}`}>
          {full ? 'Full' : `${trip.freeSeats} seat${trip.freeSeats > 1 ? 's' : ''} left`}
        </span>
      </div>
      <div className="trip-side">
        <div className="price">
          {trip.pricePerSeat} сом <small>per seat</small>
        </div>
        <a className={`btn ${full ? 'btn-outline' : 'btn-lane'}`} href={`/trips/${trip.id}`}>
          {full ? 'View ride' : 'Book a seat'}
        </a>
      </div>
    </article>
  )
}

function App() {
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const [date, setDate] = useState('')
  const [seats, setSeats] = useState(1)
  const [query, setQuery] = useState({ from: '', to: '', date: '', seats: 1 })

  const results = TRIPS.filter(
    (t) =>
      t.origin.toLowerCase().includes(query.from.trim().toLowerCase()) &&
      t.destination.toLowerCase().includes(query.to.trim().toLowerCase()) &&
      (!query.date || t.departure.startsWith(query.date)) &&
      t.freeSeats >= query.seats,
  )

  const swap = () => {
    setFrom(to)
    setTo(from)
  }
  const submit = (e: FormEvent) => {
    e.preventDefault()
    setQuery({ from, to, date, seats })
  }

  return (
    <div className="page">
      <header className="site-header">
        <div className="wrap">
          <a className="brand" href="/">
            <svg width="30" height="30" viewBox="0 0 30 30" aria-hidden="true">
              <circle cx="6" cy="22" r="4" fill="none" stroke="#fff" strokeWidth="2.5" />
              <circle cx="24" cy="8" r="4" fill="#ffc533" />
              <path d="M9 19 C 14 15, 16 15, 21 11" stroke="#ffc533" strokeWidth="2.5" strokeDasharray="3 3" fill="none" />
            </svg>
            ShareRide
          </a>
          <nav className="nav" aria-label="Main navigation">
            <a href="/trips" aria-current="page">Find a ride</a>
            <a href="/trips/new">Offer a ride</a>
            <a href="/my-trips">My trips</a>
            <a href="/my-bookings">My bookings</a>
          </nav>
          <div className="auth">
            <a className="btn btn-ghost" href="/login">Log in</a>
            <a className="btn btn-lane" href="/register">Sign up</a>
          </div>
        </div>
      </header>

      <section className="hero">
        <div className="wrap">
          <h1>Travel between cities with drivers going your way</h1>
          <p>Book a seat on a ride that is already leaving, or offer your empty seats and split the cost of the road.</p>
        </div>
      </section>

      <main className="wrap">
        <form className="search" onSubmit={submit} role="search">
          <div className="field">
            <label htmlFor="from">From</label>
            <input id="from" list="cities" placeholder="City" value={from} onChange={(e) => setFrom(e.target.value)} />
          </div>
          <button type="button" className="swap" onClick={swap} aria-label="Swap origin and destination">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M7 4v14M3 14l4 4 4-4M17 20V6M13 10l4-4 4 4" />
            </svg>
          </button>
          <div className="field">
            <label htmlFor="to">To</label>
            <input id="to" list="cities" placeholder="City" value={to} onChange={(e) => setTo(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="date">Date</label>
            <input id="date" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="seats">Seats</label>
            <input id="seats" type="number" min={1} max={8} value={seats} onChange={(e) => setSeats(Math.max(1, Number(e.target.value) || 1))} />
          </div>
          <button type="submit" className="btn btn-lane">Search rides</button>
          <datalist id="cities">
            {CITIES.map((c) => <option key={c} value={c} />)}
          </datalist>
        </form>

        <div className="trust">
          <div><h3>Pay the driver, nothing extra</h3><p>ShareRide adds no commission. The price you see is the price of the seat.</p></div>
          <div><h3>Know who is driving</h3><p>Every driver has a profile and ratings from passengers who rode with them.</p></div>
          <div><h3>Book 3 seats, save 10%</h3><p>Travelling as a group? The discount is applied automatically when you book.</p></div>
        </div>

        <section className="section" aria-labelledby="up-title">
          <div className="section-head">
            <h2 id="up-title">Upcoming rides</h2>
            <p>{results.length} {results.length === 1 ? 'ride' : 'rides'} found</p>
          </div>
          <div className="trips">
            {results.length > 0 ? (
              results.map((t) => <TripCard key={t.id} trip={t} />)
            ) : (
              <div className="empty">
                <strong>No rides match your search</strong>
                Try another date or fewer seats, or offer a ride on this route yourself.
              </div>
            )}
          </div>
        </section>

        <section className="section" aria-labelledby="pop-title">
          <div className="section-head">
            <h2 id="pop-title">Popular routes</h2>
            <p>Prices are per seat</p>
          </div>
          <div className="routes">
            {POPULAR.map((r) => (
              <a key={r.to} className="route-tile" href={`/trips?from=${r.from}&to=${r.to}`}>
                <strong>{r.from} to {r.to}</strong>
                <span>from {r.price} сом</span>
              </a>
            ))}
          </div>
        </section>
      </main>

      <footer className="site-footer">
        <div className="wrap">
          <span>ShareRide, a university OOP project</span>
          <span>Bishkek, Kyrgyzstan</span>
        </div>
      </footer>
    </div>
  )
}

export default App
