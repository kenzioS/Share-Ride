import { Route, Routes } from 'react-router-dom'
import './App.css'
import Layout from './Layout'
import Home from './pages/Home'
import { Login, Register } from './pages/Auth'
import { MyBookings, MyTrips, OfferRide } from './pages/Pages'

function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Home />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/trips/new" element={<OfferRide />} />
        <Route path="/my-trips" element={<MyTrips />} />
        <Route path="/my-bookings" element={<MyBookings />} />
      </Route>
    </Routes>
  )
}

export default App
