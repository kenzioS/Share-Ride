# DB slides (2 slides for the shared deck)

Copy these into the team deck. The picture is `docs/images/erd.png`.

---

## Slide 1: Data model, four tables

**Title:** Data model: four tables, one source of truth

**On the slide:**
- Picture: the ER diagram (`docs/images/erd.png`)
- **One-to-many:** a driver has many trips; a trip has many bookings; a passenger makes many bookings
- **Many-to-many with data:** `Booking` links passengers and trips and stores seats, price, status
- **One-to-one:** a booking has at most one review, so a ride is rated once
- Free seats and driver rating are **calculated, never stored**

**What to say (about 40 seconds):**
"Everything lives in four tables. The interesting one is Booking: it connects passengers to trips, and it also carries
its own data, so it is a table of its own. A review belongs to exactly one booking, which is how we make sure a ride is
rated only once. Numbers like free seats are calculated from the bookings, so they can never be out of date."

---

## Slide 2: Inheritance and database rules

**Title:** Inheritance and rules the database enforces

**Left side (inheritance):**
```
TimeStampedModel (abstract)   created_at, updated_at
   |-- Trip
   |-- Booking
   |-- Review
AbstractUser -> User          role, phone
QuerySet -> TripQuerySet      search, sorted_by, with_rating, for_list
```

**Right side (the database refuses nonsense):**
- a trip needs at least 1 seat and a price above 0
- a booking needs at least 1 seat
- a passenger has only 1 confirmed booking per trip
- a rating is 1 to 5
- a booking has at most 1 review

**Bottom line:** two lines of defence: services explain the rule, the database enforces it. Every rule has a test (see `docs/TEST_PLAN.md`).

**What to say (about 50 seconds):**
"We wrote the two timestamp columns once, in an abstract base class, and three tables inherit them; the base class
itself has no table. Our user extends Django's AbstractUser, and our query classes extend QuerySet so searches can be
chained. On the right are the rules the database itself enforces. Even if our Python code had a bug, it cannot save a
trip with zero seats or a rating of nine."

**Live demo cues (30 seconds, optional):**
1. `python manage.py shell`, then `Trip.__mro__` to show the inheritance chain
2. `python manage.py sqlmigrate rides 0001` to show the real SQL with the CHECK rules
3. Open `/admin/rides/trip/` to show trips, free seats and bookings from `seed_demo`
