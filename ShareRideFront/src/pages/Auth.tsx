import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import './Auth.css'

type Errors = Record<string, string>
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

type FieldProps = {
  id: string
  label: string
  value: string
  onChange: (v: string) => void
  error?: string
  type?: string
  hint?: string
  autoComplete?: string
}

export function Field({ id, label, value, onChange, error, type = 'text', hint, autoComplete }: FieldProps) {
  const [show, setShow] = useState(false)
  const isPassword = type === 'password'
  return (
    <div className={`field ${error ? 'has-error' : ''}`}>
      <label htmlFor={id}>{label}</label>
      <div className="input-row">
        <input
          id={id}
          type={isPassword && show ? 'text' : type}
          value={value}
          autoComplete={autoComplete}
          aria-invalid={!!error}
          aria-describedby={error ? `${id}-error` : undefined}
          onChange={(e) => onChange(e.target.value)}
        />
        {isPassword && (
          <button type="button" className="toggle" onClick={() => setShow(!show)}>
            {show ? 'Hide' : 'Show'}
          </button>
        )}
      </div>
      {error ? (
        <span id={`${id}-error`} className="error" role="alert">{error}</span>
      ) : (
        hint && <span className="hint">{hint}</span>
      )}
    </div>
  )
}

export function Login() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState<Errors>({})
  const [sent, setSent] = useState(false)

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const next: Errors = {}
    if (!EMAIL.test(email)) next.email = 'Enter a valid email address.'
    if (!password) next.password = 'Enter your password.'
    setErrors(next)
    setSent(Object.keys(next).length === 0)
    // TODO: when the form is valid, call the login API here.
  }

  return (
    <main className="auth-page">
      <form className="auth-card" onSubmit={submit} noValidate>
        <h1>Welcome back</h1>
        <p className="sub">Log in to book seats and manage your rides.</p>
        {sent && <div className="notice">Form is valid. The API is not connected yet.</div>}
        <Field id="email" label="Email" type="email" value={email} onChange={setEmail} error={errors.email} autoComplete="email" />
        <Field id="password" label="Password" type="password" value={password} onChange={setPassword} error={errors.password} autoComplete="current-password" />
        <button type="submit" className="btn btn-lane">Log in</button>
        <p className="switch">New to ShareRide? <Link to="/register">Create an account</Link></p>
      </form>
    </main>
  )
}

export function Register() {
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [role, setRole] = useState<'passenger' | 'driver'>('passenger')
  const [errors, setErrors] = useState<Errors>({})
  const [sent, setSent] = useState(false)

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const next: Errors = {}
    if (name.trim().length < 2) next.name = 'Enter your name.'
    if (!EMAIL.test(email)) next.email = 'Enter a valid email address.'
    if (password.length < 8) next.password = 'Use at least 8 characters.'
    if (confirm !== password) next.confirm = 'Passwords do not match.'
    setErrors(next)
    setSent(Object.keys(next).length === 0)
    // TODO: when the form is valid, call the register API here (send name, email, password, role).
  }

  return (
    <main className="auth-page">
      <form className="auth-card" onSubmit={submit} noValidate>
        <h1>Create your account</h1>
        <p className="sub">One account to book seats and offer rides.</p>
        {sent && <div className="notice">Form is valid. The API is not connected yet.</div>}
        <div className="field">
          <span className="label" id="role-label">I am a</span>
          <div className="roles" role="radiogroup" aria-labelledby="role-label">
            {(['passenger', 'driver'] as const).map((r) => (
              <label key={r} className={`role ${role === r ? 'on' : ''}`}>
                <input type="radio" name="role" value={r} checked={role === r} onChange={() => setRole(r)} />
                <strong>{r === 'passenger' ? 'Passenger' : 'Driver'}</strong>
                <span>{r === 'passenger' ? 'Book seats on rides' : 'Offer rides, share costs'}</span>
              </label>
            ))}
          </div>
        </div>
        <Field id="name" label="Full name" value={name} onChange={setName} error={errors.name} autoComplete="name" />
        <Field id="email" label="Email" type="email" value={email} onChange={setEmail} error={errors.email} autoComplete="email" />
        <Field id="password" label="Password" type="password" value={password} onChange={setPassword} error={errors.password} hint="At least 8 characters." autoComplete="new-password" />
        <Field id="confirm" label="Repeat password" type="password" value={confirm} onChange={setConfirm} error={errors.confirm} autoComplete="new-password" />
        <button type="submit" className="btn btn-lane">Sign up</button>
        <p className="switch">Already have an account? <Link to="/login">Log in</Link></p>
      </form>
    </main>
  )
}
