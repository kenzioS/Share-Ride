## Inheritance

### The idea in one minute

Inheritance means a new class starts from an existing one and adds only what is different. Think of a family recipe:
"make the base dough, then add cheese". You do not copy the whole dough recipe; you point to it. In code this is an
**is-a** relationship: a `Trip` *is a* `TimeStampedModel` (a thing that knows when it was created and last changed).

### Where Share-Ride uses it (database layer)

| Child class | Parent class | What the child gets for free | File |
|---|---|---|---|
| `Trip`, `Booking`, `Review` | `TimeStampedModel` (abstract) | `created_at` and `updated_at`, filled in automatically | `rides/models.py` |
| `TimeStampedModel` | `models.Model` | The machinery that turns a class into a database table | `rides/models.py` |
| `User` | `AbstractUser` | Username, hashed password, email, login, permissions | `accounts/models.py` |
| `TripQuerySet`, `BookingQuerySet`, `ReviewQuerySet` | `models.QuerySet` | `filter`, `order_by`, `count`... plus our own questions (`search`, `sorted_by`, `with_rating`) that can be chained | `rides/querysets.py` |
| `User.Role`, `Trip.Status`, `Booking.Status` | `models.TextChoices` | A fixed list of allowed values with readable labels | `accounts/models.py`, `rides/models.py` |

The service, pricing and view classes also use inheritance. They are described in the other authors' sections of this report.

### The main example: one base class, three tables

```python
class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True          # "do not make a table for me"

class Trip(TimeStampedModel):    # Trip IS-A TimeStampedModel
    ...
```

`abstract = True` is the key line. Django creates **no table** for `TimeStampedModel`. Instead it copies the two
columns into the table of every class that inherits from it.

### Proof (run it yourself in `python manage.py shell`)

```
Trip   : Trip -> TimeStampedModel
Booking: Booking -> TimeStampedModel
Review : Review -> TimeStampedModel
User   : User -> AbstractUser -> AbstractBaseUser -> PermissionsMixin
TimeStampedModel is abstract: True
rides_trip     has created_at/updated_at: True
rides_booking  has created_at/updated_at: True
rides_review   has created_at/updated_at: True
table rides_timestampedmodel exists: False
```

The chains are the classes' *method resolution order*: Python looks for a method in the child first, then in each
parent in turn. These facts are also checked by the automated tests
(`RelationsAndInheritanceTests` in `tests/test_models.py`).

### Why an abstract base class

Django offers three kinds of model inheritance:

| Kind | What happens | Our verdict |
|---|---|---|
| **Abstract base class** | No table for the parent; children get its fields | **Chosen.** We only want shared columns. |
| Multi-table inheritance | The parent has its own table and every query joins it to the child | Slower, and nothing here needs it. |
| Proxy model | Same table, different Python behaviour | Not needed: we add no new behaviour to existing tables. |

Without inheritance the two timestamp columns would be written three times. Fixing a mistake (for example, adding
`editable=False`) would mean three edits, and forgetting one creates a silent bug.

### What we kept simple on purpose

- The hierarchy is one level deep. Deep chains are hard to read and hard to explain.
- `TimeStampedModel` holds only fields, no business logic. Rules live in services, not in base classes.
- We inherit only for a true *is-a* relationship. A booking is **not** a kind of trip, so it does not inherit from `Trip`;
  it *refers to* a trip with a foreign key (composition).

## Data model and relationships

Four tables store everything: `accounts_user`, `rides_trip`, `rides_booking` and `rides_review`.

![ER diagram](../images/erd.png)

- **One-to-many:** one driver has many trips; one trip has many bookings; one passenger makes many bookings.
- **Many-to-many with data:** `Booking` links passengers and trips and also stores seats, price and status, so it is a table of its own.
- **One-to-one:** a booking has at most one review, so a ride can be rated only once.
- **Calculated, not stored:** free seats, "is full" and a driver's rating are computed from the other rows, so they can never be out of date.
- **Two lines of defence:** the database refuses nonsense (zero seats, rating 9, two confirmed bookings of one trip by one passenger), and the services check the same rules first and explain them to the user.

The full tables, column by column, are in [DATA_MODEL.md](../DATA_MODEL.md). That file is generated from the models, so it always matches the code.

## Test results

<!--TEST_SUMMARY-->
