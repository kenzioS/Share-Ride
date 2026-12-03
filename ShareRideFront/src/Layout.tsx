import { Link, NavLink, Outlet } from 'react-router-dom'

export default function Layout() {
  return (
    <div className="page">
      <header className="site-header">
        <div className="wrap">
          <Link className="brand" to="/">
            <svg width="30" height="30" viewBox="0 0 30 30" aria-hidden="true">
              <circle cx="6" cy="22" r="4" fill="none" stroke="#fff" strokeWidth="2.5" />
              <circle cx="24" cy="8" r="4" fill="#ffc533" />
              <path d="M9 19 C 14 15, 16 15, 21 11" stroke="#ffc533" strokeWidth="2.5" strokeDasharray="3 3" fill="none" />
            </svg>
            ShareRide
          </Link>
          <nav className="nav" aria-label="Main navigation">
            <NavLink to="/" end>Find a ride</NavLink>
            <NavLink to="/trips/new">Offer a ride</NavLink>
            <NavLink to="/my-trips">My trips</NavLink>
            <NavLink to="/my-bookings">My bookings</NavLink>
          </nav>
          <div className="auth">
            <Link className="btn btn-ghost" to="/login">Log in</Link>
            <Link className="btn btn-lane" to="/register">Sign up</Link>
          </div>
        </div>
      </header>

      <Outlet />

      <footer className="site-footer">
        <div className="wrap">
          <span>ShareRide, a university OOP project</span>
          <span>Bishkek, Kyrgyzstan</span>
        </div>
      </footer>
    </div>
  )
}
