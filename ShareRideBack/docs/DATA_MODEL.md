# Data model

> Generated from the Django models by `python tools/gen_data_model.py`. Do not edit by hand: change the models, or the notes inside that script, and run it again. `python tools/gen_data_model.py --check` tells you if this file is out of date.

## Overview

Four tables hold all the data of Share-Ride. Django creates them from the models in `accounts/models.py` and `rides/models.py` through the migrations (see the real SQL with `python manage.py sqlmigrate rides 0001`).

| Table | Holds | Rows are created by |
|---|---|---|
| `accounts_user` | People with an account (drivers and passengers) | Sign-up form, admin, `seed_demo` |
| `rides_trip` | Trips offered by drivers | A driver's trip form |
| `rides_booking` | Seats booked on a trip | `BookingService.book()` |
| `rides_review` | A passenger's rating of a driver | `ReviewService` |

## Entity-relationship diagram

![ER diagram](images/erd.png)

```mermaid
erDiagram
    USER ||--o{ TRIP : "driver"
    TRIP ||--o{ BOOKING : "trip"
    USER ||--o{ BOOKING : "passenger"
    BOOKING ||--o| REVIEW : "booking"
    USER {
        int id PK
        string username
        string email
        string role
        string phone
    }
    TRIP {
        int id PK
        datetime created_at
        datetime updated_at
        int driver FK
        string from_city
        string to_city
        string car_brand
        datetime departure
        decimal price_per_seat
        int total_seats
        string status
    }
    BOOKING {
        int id PK
        datetime created_at
        datetime updated_at
        int trip FK
        int passenger FK
        int seats
        decimal total_price
        string pricing_plan
        string status
    }
    REVIEW {
        int id PK
        datetime created_at
        datetime updated_at
        int booking FK
        int rating
        text comment
    }
```

## Relationships

| Relation | Kind | Reach it from the other side with | What it means | When the parent is deleted |
|---|---|---|---|---|
| `Trip.driver` to `User` | many-to-one | `.trips` | A driver offers many trips; a trip has exactly one driver. | Deleting a user deletes their trips, because a trip must never point to a missing driver. |
| `Booking.trip` to `Trip` | many-to-one | `.bookings` | A trip has many bookings; a booking belongs to one trip. | Deleting a trip deletes its bookings. (The site refuses to delete a trip that has bookings; it cancels it instead.) |
| `Booking.passenger` to `User` | many-to-one | `.bookings` | A passenger makes many bookings; a booking belongs to one passenger. | Deleting a user deletes their bookings. |
| `Review.booking` to `Booking` | one-to-one | `.review` | A booking has at most one review; a review belongs to exactly one booking. | Deleting a booking deletes its review. |

Booking is the link between passengers and trips: one passenger can book many trips, and one trip can have many passengers. That is a **many-to-many** relationship, stored as a table of its own because it carries data (seats, price, status).

## Tables

### `accounts_user` (User)

A person with an account. The role decides what they may do: drivers publish trips, passengers book seats.

| Column | Type | Required | Default | Key | Notes |
|---|---|---|---|---|---|
| `id` | BigAutoField | no |  | PK | Automatic number. |
| `password` | CharField(128) | yes |  |  | Stored as a hash, never as readable text. |
| `last_login` | DateTimeField | no |  |  | Inherited from Django's `AbstractUser`. |
| `is_superuser` | BooleanField | no | `False` |  | Inherited from Django's `AbstractUser`. |
| `username` | CharField(150) | yes |  | unique | Inherited from Django's `AbstractUser`. |
| `first_name` | CharField(150) | no |  |  | Inherited from Django's `AbstractUser`. |
| `last_name` | CharField(150) | no |  |  | Inherited from Django's `AbstractUser`. |
| `email` | EmailField(254) | no |  |  | Inherited from Django's `AbstractUser`. |
| `is_staff` | BooleanField | no | `False` |  | Inherited from Django's `AbstractUser`. |
| `is_active` | BooleanField | no | `True` |  | Inherited from Django's `AbstractUser`. |
| `date_joined` | DateTimeField | no | automatic |  | Inherited from Django's `AbstractUser`. |
| `role` | CharField(10) | no | `passenger` |  | `driver` or `passenger`. Decides what the person may do. |
| `phone` | CharField(20) | no |  |  | Optional. A driver sees it for the passengers who booked. |

### `rides_trip` (Trip)

A trip offered by a driver. One row is one note on the bulletin board.

| Column | Type | Required | Default | Key | Notes |
|---|---|---|---|---|---|
| `id` | BigAutoField | no |  | PK | Automatic number. |
| `created_at` | DateTimeField | no |  |  | Filled in automatically (from the abstract `TimeStampedModel`). |
| `updated_at` | DateTimeField | no |  |  | Filled in automatically (from the abstract `TimeStampedModel`). |
| `driver` | ForeignKey to User | yes |  | FK | Who offers the trip. |
| `from_city` | CharField(100) | yes |  |  |  |
| `to_city` | CharField(100) | yes |  |  |  |
| `car_brand` | CharField(50) | yes |  |  | The make and model the driver will come in, for example `Toyota Camry`. |
| `departure` | DateTimeField | yes |  |  | One date-and-time column (not two), so 'has it already left?' is a single comparison. |
| `price_per_seat` | DecimalField(8,2) | yes |  |  | KGS per seat, 2 decimals. |
| `total_seats` | PositiveSmallIntegerField | yes |  |  | Seats the driver offers (1 to 8). Free seats are calculated, not stored. |
| `status` | CharField(10) | no | `open` |  | `open` or `cancelled`. |

Rules the database enforces on this table:

| Constraint | Kind | Meaning |
|---|---|---|
| `trip_has_at_least_one_seat` | CHECK | A trip must offer at least one seat. |
| `trip_price_is_positive` | CHECK | A seat costs more than zero. |

### `rides_booking` (Booking)

A passenger's reservation of seats on a trip. It links passengers and trips (many to many) and keeps its own data: seats, price, status.

| Column | Type | Required | Default | Key | Notes |
|---|---|---|---|---|---|
| `id` | BigAutoField | no |  | PK | Automatic number. |
| `created_at` | DateTimeField | no |  |  | Filled in automatically (from the abstract `TimeStampedModel`). |
| `updated_at` | DateTimeField | no |  |  | Filled in automatically (from the abstract `TimeStampedModel`). |
| `trip` | ForeignKey to Trip | yes |  | FK | The trip that was booked. |
| `passenger` | ForeignKey to User | yes |  | FK | Who booked. |
| `seats` | PositiveSmallIntegerField | yes |  |  | How many seats were booked at once. |
| `total_price` | DecimalField(10,2) | yes |  |  | Price locked at booking time, so a later price change does not alter old bookings. |
| `pricing_plan` | CharField(50) | no | `Standard price` |  | Which tariff was used, for example `Group discount`. |
| `status` | CharField(10) | no | `confirmed` |  | `confirmed` or `cancelled`. A cancelled booking stays as history but frees its seats. |

Rules the database enforces on this table:

| Constraint | Kind | Meaning |
|---|---|---|
| `one_active_booking_per_passenger_per_trip` | UNIQUE | A passenger can have only ONE confirmed booking on a trip. A cancelled booking does not count, so they can book again. |
| `booking_has_at_least_one_seat` | CHECK | A booking must take at least one seat. |

### `rides_review` (Review)

A passenger's rating of the driver, tied to one booking, so a ride can be reviewed only once.

| Column | Type | Required | Default | Key | Notes |
|---|---|---|---|---|---|
| `id` | BigAutoField | no |  | PK | Automatic number. |
| `created_at` | DateTimeField | no |  |  | Filled in automatically (from the abstract `TimeStampedModel`). |
| `updated_at` | DateTimeField | no |  |  | Filled in automatically (from the abstract `TimeStampedModel`). |
| `booking` | OneToOneField to Booking | yes |  | FK, unique | The ride being reviewed. One-to-one: a ride can be reviewed only once. |
| `rating` | PositiveSmallIntegerField | yes |  |  | 1 to 5. |
| `comment` | TextField | no |  |  | Optional text. |

Rules the database enforces on this table:

| Constraint | Kind | Meaning |
|---|---|---|
| `review_rating_between_1_and_5` | CHECK | A rating is 1, 2, 3, 4 or 5. |

## Values that are calculated, not stored

| Value | How it is calculated |
|---|---|
| `Trip.booked_seats` | Sum of `seats` over the trip's confirmed bookings. |
| `Trip.free_seats` | `total_seats - booked_seats`. A stored number could drift out of sync after a cancellation; a calculated one cannot. |
| `Trip.is_full` | `free_seats <= 0`. |
| `Trip.is_past`, `Trip.is_cancelled` | From `departure` compared with now, and from `status`. |
| `driver_rating`, `driver_review_count` | Average and count of the ratings on all of a driver's trips (`Trip.objects.with_rating()`). |
| `Booking.can_be_reviewed` | Confirmed booking, the trip has departed, and no review yet. |

## Rules in the database and rules in Python

The constraints above are the **second line of defence**: even a bug in our Python code cannot save a trip with zero seats or a rating of 9. The first line is the validation in forms and services (`rides/services/`, described in `docs/RULES.md`), which gives the user a friendly message before the database is ever asked.

## What changed from the first draft

- The first draft (`schema.sql`) was written for PostgreSQL, but the project runs on SQLite. Django models and migrations are now the single source of truth, and the same models work on either database.
- A separate `users` table duplicated Django's own user table. We extend Django's `AbstractUser` instead, so passwords are hashed and login works out of the box.
- Bookings could not be cancelled and a passenger could book the same trip twice. Now there is a `status` and a partial unique constraint (one confirmed booking per passenger per trip).
- Reviews pointed at a trip, a passenger and a driver separately, so one passenger could review a trip many times. Now a review belongs to one booking (one-to-one) and the driver is found through it.
- The trip date and start time were two columns. They are now one `departure` column.
- Every table now has `created_at` and `updated_at`, inherited from one abstract base class.

## See it yourself

```
python manage.py sqlmigrate rides 0001      the SQL that creates the tables
python manage.py shell                      then:  print(Trip.objects.search('bish').sorted_by('cheapest').query)
python tools/gen_data_model.py --check      is this document up to date?
```
