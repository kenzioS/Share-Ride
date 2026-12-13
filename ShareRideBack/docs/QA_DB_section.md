## DB: likely professor questions

Paste this section into `docs/QA.md`. Every answer can be shown live; the test names are real.

### 1. Why an abstract base class instead of copying the two timestamp fields?

`TimeStampedModel` is written once and `Trip`, `Booking` and `Review` inherit `created_at` and `updated_at` from it. A fix
is made in one place instead of three, and forgetting one copy cannot happen. `abstract = True` tells Django not to make a
table for the base class: there is no `rides_timestampedmodel` table, but each of the three real tables has the two columns.
The other Django options (multi-table inheritance) would add a table and a JOIN to every query for no benefit.
Proof: `RelationsAndInheritanceTests.test_the_abstract_base_class_has_no_table_of_its_own`.

### 2. How do you stop a passenger booking the same trip twice?

Two lines of defence. `BookingService` checks first and gives the user a clear message. Behind it, the database has a
partial unique constraint, `one_active_booking_per_passenger_per_trip`, on (trip, passenger) where the status is `confirmed`,
so even a bug in our Python code cannot create the duplicate. A cancelled booking does not count, so the passenger can book
again after cancelling. Proof: `BookingModelTests.test_a_passenger_cannot_have_two_confirmed_bookings_on_one_trip` and
`test_after_cancelling_the_same_passenger_can_book_again`.

### 3. Why is `free_seats` not a column in the database?

A stored number can drift out of sync: a cancellation, a deleted booking or two people booking at once, and the number is
wrong. So it is calculated each time: `total_seats` minus the seats of the confirmed bookings. Cancelled bookings
automatically give their seats back. Proof: `TripSeatTests.test_free_seats_follow_a_cancellation_immediately` and
`test_seat_numbers_are_not_database_columns`.

### 4. Why Django models and migrations instead of the original `schema.sql`?

Models and migrations are the single source of truth: the same code works on SQLite or PostgreSQL, migrations record every
change to the tables like version control, and `AbstractUser` gives hashed passwords and login for free. The first
`schema.sql` was written for PostgreSQL while we run SQLite, duplicated Django's user table, and had gaps (bookings could not
be cancelled, a passenger could review one trip many times). `docs/DATA_MODEL.md` is generated from the models, so it cannot
drift from the code (`python tools/gen_data_model.py --check`).

### 5. What is the N+1 problem and how did you avoid it?

Showing 20 trip cards naively asks the database 1 question for the list, then 1 per trip for the driver and 1 per trip for
the seats: 41 queries. `Trip.objects.for_list()` loads the driver, the rating and the booked seats inside the same query,
so a whole page costs 1. Proof: `TripListQueryTests.test_for_list_loads_a_whole_page_of_cards_in_one_query` uses
`assertNumQueries(1)`, and the test next to it shows the same page without the shortcut needs many queries.
