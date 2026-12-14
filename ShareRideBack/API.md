# Passenger booking API

Session-authenticated JSON endpoints for passengers. Login through
`/accounts/login/` first; state-changing calls also need the CSRF token
(the `csrftoken` cookie and the `X-CSRFToken` header) when CSRF checks are on.

All endpoints are under `/api/`.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/bookings/` | List my bookings |
| `POST` | `/api/trips/<trip_id>/bookings/` | Book seats (`{"seats": 2}`) |
| `POST` | `/api/bookings/<booking_id>/cancel/` | Cancel my confirmed booking |
| `POST` | `/api/bookings/<booking_id>/review/` | Review a finished ride (`{"rating": 1-5, "comment": "..."}`) |
| `GET` | `/api/trips/<trip_id>/reviews/` | List reviews for a trip |

## Rules enforced by the service layer

- Only users with the `passenger` role can book or review.
- A driver cannot book a seat on their own trip.
- Cancelled or already-departed trips cannot be booked.
- Seats are counted from confirmed bookings only; cancelled bookings return
  their seats.
- A passenger has at most one confirmed booking per trip; after cancelling they
  may book again.
- A booking can be cancelled only before departure and only once.
- One passenger booking 3 or more seats at once gets a 10% discount on the whole booking (`pricing_plan` becomes `Group discount`).
- A ride can be reviewed only after it has finished, only by the passenger who
  booked it, and only once.

## Responses

- `201` with `{"booking": ...}` or `{"review": ...}` on create.
- `200` with `{"booking": ...}` on cancel / book lists.
- `400` with `{"errors": {...}}` when input or a business rule is invalid.
- `401` when not logged in.
- `403` when the user is not a passenger.
- `404` when the trip or booking does not exist (or belongs to someone else).

Seat availability is checked inside a transaction with `select_for_update`, so
concurrent bookings cannot overfill a trip on databases that support row locks.
