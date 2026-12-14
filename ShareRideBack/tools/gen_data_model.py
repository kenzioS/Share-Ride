"""Build docs/DATA_MODEL.md and the ER diagram from the REAL Django models.

    python tools/gen_data_model.py            write docs/DATA_MODEL.md, docs/images/erd.dot (and erd.png if Graphviz is installed)
    python tools/gen_data_model.py --check    do not write; exit 1 if the saved file is out of date

The tables, columns, types, constraints and relations are read from the models themselves, so the document
cannot drift away from the code. Only the plain-English notes below are written by hand: edit them here.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent  # the ShareRideBack folder (where manage.py is)
sys.path.insert(0, str(BACKEND))
os.chdir(BACKEND)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()
from django.apps import apps  # noqa: E402
from django.db import models  # noqa: E402

MODELS = ["accounts.User", "rides.Trip", "rides.Booking", "rides.Review"]

PURPOSE = {
    "accounts.User": "A person with an account. The role decides what they may do: drivers publish trips, passengers book seats.",
    "rides.Trip": "A trip offered by a driver. One row is one note on the bulletin board.",
    "rides.Booking": "A passenger's reservation of seats on a trip. It links passengers and trips (many to many) and keeps its own data: seats, price, status.",
    "rides.Review": "A passenger's rating of the driver, tied to one booking, so a ride can be reviewed only once.",
}

COLUMN_NOTES = {
    "accounts.User.role": "`driver` or `passenger`. Decides what the person may do.",
    "accounts.User.phone": "Optional. A driver sees it for the passengers who booked.",
    "accounts.User.password": "Stored as a hash, never as readable text.",
    "rides.Trip.driver": "Who offers the trip.",
    "rides.Trip.car_brand": "The make and model the driver will come in, for example `Toyota Camry`.",
    "rides.Trip.departure": "One date-and-time column (not two), so 'has it already left?' is a single comparison.",
    "rides.Trip.price_per_seat": "KGS per seat, 2 decimals.",
    "rides.Trip.total_seats": "Seats the driver offers (1 to 8). Free seats are calculated, not stored.",
    "rides.Trip.status": "`open` or `cancelled`.",
    "rides.Booking.trip": "The trip that was booked.",
    "rides.Booking.passenger": "Who booked.",
    "rides.Booking.seats": "How many seats were booked at once.",
    "rides.Booking.total_price": "Price locked at booking time, so a later price change does not alter old bookings.",
    "rides.Booking.pricing_plan": "Which tariff was used, for example `Group discount`.",
    "rides.Booking.status": "`confirmed` or `cancelled`. A cancelled booking stays as history but frees its seats.",
    "rides.Review.booking": "The ride being reviewed. One-to-one: a ride can be reviewed only once.",
    "rides.Review.rating": "1 to 5.",
    "rides.Review.comment": "Optional text.",
}
INHERITED_USER_FIELDS = {"password", "last_login", "is_superuser", "username", "first_name", "last_name",
                         "email", "is_staff", "is_active", "date_joined"}

CONSTRAINT_NOTES = {
    "trip_has_at_least_one_seat": "A trip must offer at least one seat.",
    "trip_price_is_positive": "A seat costs more than zero.",
    "booking_has_at_least_one_seat": "A booking must take at least one seat.",
    "one_active_booking_per_passenger_per_trip": "A passenger can have only ONE confirmed booking on a trip. A cancelled booking does not count, so they can book again.",
    "review_rating_between_1_and_5": "A rating is 1, 2, 3, 4 or 5.",
}

# (what the relation means, what happens on delete)
RELATION_NOTES = {
    "rides.Trip.driver": ("A driver offers many trips; a trip has exactly one driver.",
                          "Deleting a user deletes their trips, because a trip must never point to a missing driver."),
    "rides.Booking.trip": ("A trip has many bookings; a booking belongs to one trip.",
                           "Deleting a trip deletes its bookings. (The site refuses to delete a trip that has bookings; it cancels it instead.)"),
    "rides.Booking.passenger": ("A passenger makes many bookings; a booking belongs to one passenger.",
                                "Deleting a user deletes their bookings."),
    "rides.Review.booking": ("A booking has at most one review; a review belongs to exactly one booking.",
                             "Deleting a booking deletes its review."),
}

CALCULATED = [
    ("`Trip.booked_seats`", "Sum of `seats` over the trip's confirmed bookings."),
    ("`Trip.free_seats`", "`total_seats - booked_seats`. A stored number could drift out of sync after a cancellation; a calculated one cannot."),
    ("`Trip.is_full`", "`free_seats <= 0`."),
    ("`Trip.is_past`, `Trip.is_cancelled`", "From `departure` compared with now, and from `status`."),
    ("`driver_rating`, `driver_review_count`", "Average and count of the ratings on all of a driver's trips (`Trip.objects.with_rating()`)."),
    ("`Booking.can_be_reviewed`", "Confirmed booking, the trip has departed, and no review yet."),
]

SCHEMA_HISTORY = [
    "The first draft (`schema.sql`) was written for PostgreSQL, but the project runs on SQLite. Django models and migrations are now the single source of truth, and the same models work on either database.",
    "A separate `users` table duplicated Django's own user table. We extend Django's `AbstractUser` instead, so passwords are hashed and login works out of the box.",
    "Bookings could not be cancelled and a passenger could book the same trip twice. Now there is a `status` and a partial unique constraint (one confirmed booking per passenger per trip).",
    "Reviews pointed at a trip, a passenger and a driver separately, so one passenger could review a trip many times. Now a review belongs to one booking (one-to-one) and the driver is found through it.",
    "The trip date and start time were two columns. They are now one `departure` column.",
    "Every table now has `created_at` and `updated_at`, inherited from one abstract base class.",
]


MERMAID_TYPES = {
    "BigAutoField": "int", "AutoField": "int", "ForeignKey": "int", "OneToOneField": "int",
    "PositiveSmallIntegerField": "int", "CharField": "string", "EmailField": "string", "TextField": "text",
    "DateTimeField": "datetime", "DecimalField": "decimal", "BooleanField": "bool",
}


def model_key(model):
    return f"{model._meta.app_label}.{model.__name__}"


def type_of(field):
    name = type(field).__name__
    if isinstance(field, (models.ForeignKey, models.OneToOneField)):
        return f"{name} to {field.related_model.__name__}"
    if isinstance(field, models.CharField):
        return f"{name}({field.max_length})"
    if isinstance(field, models.DecimalField):
        return f"{name}({field.max_digits},{field.decimal_places})"
    return name


def key_of(field):
    marks = []
    if field.primary_key:
        marks.append("PK")
    if isinstance(field, (models.ForeignKey, models.OneToOneField)):
        marks.append("FK")
    if field.unique and not field.primary_key:
        marks.append("unique")
    return ", ".join(marks)


def default_of(field):
    if not field.has_default():
        return ""
    if callable(field.default):
        return "automatic"  # e.g. "the current time": a value that changes, so never print it
    return f"`{field.get_default()}`"


def note_of(model, field):
    key = f"{model_key(model)}.{field.name}"
    if key in COLUMN_NOTES:
        return COLUMN_NOTES[key]
    if field.name in ("created_at", "updated_at"):
        return "Filled in automatically (from the abstract `TimeStampedModel`)."
    if field.primary_key:
        return "Automatic number."
    if model_key(model) == "accounts.User" and field.name in INHERITED_USER_FIELDS:
        return "Inherited from Django's `AbstractUser`."
    return ""


def constraint_rows(model):
    rows = []
    for constraint in model._meta.constraints:
        kind = "UNIQUE" if isinstance(constraint, models.UniqueConstraint) else "CHECK"
        rows.append((constraint.name, kind, CONSTRAINT_NOTES.get(constraint.name, "(add a note in tools/gen_data_model.py)")))
    return rows


def relation_rows():
    rows = []
    for label in MODELS:
        model = apps.get_model(label)
        for field in model._meta.concrete_fields:
            if isinstance(field, (models.ForeignKey, models.OneToOneField)):
                key = f"{model_key(model)}.{field.name}"
                kind = "one-to-one" if isinstance(field, models.OneToOneField) else "many-to-one"
                meaning, on_delete = RELATION_NOTES.get(key, ("(add a note)", "(add a note)"))
                rows.append({
                    "from": model.__name__, "field": field.name, "to": field.related_model.__name__, "kind": kind,
                    "related_name": field.remote_field.related_name, "meaning": meaning, "on_delete": on_delete,
                    "action": field.remote_field.on_delete.__name__,
                })
    return rows


def mermaid():
    lines = ["erDiagram"]
    for row in relation_rows():
        left = row["to"].upper()
        right = row["from"].upper()
        symbol = "||--o|" if row["kind"] == "one-to-one" else "||--o{"
        lines.append(f'    {left} {symbol} {right} : "{row["field"]}"')
    for label in MODELS:
        model = apps.get_model(label)
        lines.append(f"    {model.__name__.upper()} {{")
        for field in model._meta.concrete_fields:
            if model_key(model) == "accounts.User" and field.name in INHERITED_USER_FIELDS - {"username", "email"}:
                continue  # keep the picture readable
            base = MERMAID_TYPES.get(type(field).__name__, "string")
            key = " PK" if field.primary_key else (" FK" if isinstance(field, (models.ForeignKey, models.OneToOneField)) else "")
            lines.append(f"        {base} {field.name}{key}")
        lines.append("    }")
    return "\n".join(lines)


def dot():
    out = ['digraph ERD {', '  rankdir=LR; splines=true; nodesep=0.6; ranksep=1.0;',
           '  node [shape=plain, fontname="Helvetica", fontsize=11];', '  edge [fontname="Helvetica", fontsize=10, color="#475569"];']
    for label in MODELS:
        model = apps.get_model(label)
        rows = []
        for field in model._meta.concrete_fields:
            if model_key(model) == "accounts.User" and field.name in INHERITED_USER_FIELDS - {"username", "email"}:
                continue
            mark = "PK" if field.primary_key else ("FK" if isinstance(field, (models.ForeignKey, models.OneToOneField)) else "")
            rows.append(f'<tr><td align="left">{field.name}</td><td align="left"><font color="#475569">{type_of(field)}</font></td>'
                        f'<td>{"<b>" + mark + "</b>" if mark else ""}</td></tr>')
        out.append(f'  {model.__name__} [label=<<table border="1" cellborder="0" cellspacing="0" cellpadding="4" color="#0f766e">'
                   f'<tr><td colspan="3" bgcolor="#0f766e"><font color="white"><b>{model._meta.db_table}</b></font></td></tr>'
                   + "".join(rows) + "</table>>];")
    for row in relation_rows():
        out.append(f'  {row["to"]} -> {row["from"]} [taillabel="1", headlabel="{"0..1" if row["kind"] == "one-to-one" else "many"}", label="{row["field"]}"];')
    out.append("}")
    return "\n".join(out)


def table_section(label):
    model = apps.get_model(label)
    lines = [f"### `{model._meta.db_table}` ({model.__name__})", "", PURPOSE[label], "",
             "| Column | Type | Required | Default | Key | Notes |", "|---|---|---|---|---|---|"]
    for field in model._meta.concrete_fields:
        required = "no" if (field.blank or field.primary_key or field.has_default() or field.name in ("created_at", "updated_at")) else "yes"
        lines.append(f"| `{field.name}` | {type_of(field)} | {required} | {default_of(field)} | {key_of(field)} | {note_of(model, field)} |")
    rows = constraint_rows(model)
    if rows:
        lines += ["", "Rules the database enforces on this table:", "", "| Constraint | Kind | Meaning |", "|---|---|---|"]
        lines += [f"| `{name}` | {kind} | {meaning} |" for name, kind, meaning in rows]
    return "\n".join(lines)


def build():
    parts = [
        "# Data model",
        "",
        "> Generated from the Django models by `python tools/gen_data_model.py`. Do not edit by hand: change the models, "
        "or the notes inside that script, and run it again. `python tools/gen_data_model.py --check` tells you if this file is out of date.",
        "",
        "## Overview",
        "",
        "Four tables hold all the data of Share-Ride. Django creates them from the models in `accounts/models.py` and "
        "`rides/models.py` through the migrations (see the real SQL with `python manage.py sqlmigrate rides 0001`).",
        "",
        "| Table | Holds | Rows are created by |",
        "|---|---|---|",
        "| `accounts_user` | People with an account (drivers and passengers) | Sign-up form, admin, `seed_demo` |",
        "| `rides_trip` | Trips offered by drivers | A driver's trip form |",
        "| `rides_booking` | Seats booked on a trip | `BookingService.book()` |",
        "| `rides_review` | A passenger's rating of a driver | `ReviewService` |",
        "",
        "## Entity-relationship diagram",
        "",
        "![ER diagram](images/erd.png)",
        "",
        "```mermaid",
        mermaid(),
        "```",
        "",
        "## Relationships",
        "",
        "| Relation | Kind | Reach it from the other side with | What it means | When the parent is deleted |",
        "|---|---|---|---|---|",
    ]
    for r in relation_rows():
        reverse = f"`.{r['related_name']}`" if r["related_name"] else "(none)"
        if r["kind"] == "one-to-one":
            reverse = f"`.{r['related_name']}`"
        parts.append(f"| `{r['from']}.{r['field']}` to `{r['to']}` | {r['kind']} | {reverse} | {r['meaning']} | {r['on_delete']} |")
    parts += [
        "",
        "Booking is the link between passengers and trips: one passenger can book many trips, and one trip can have "
        "many passengers. That is a **many-to-many** relationship, stored as a table of its own because it carries data "
        "(seats, price, status).",
        "",
        "## Tables",
        "",
    ]
    parts += [table_section(label) + "\n" for label in MODELS]
    parts += [
        "## Values that are calculated, not stored",
        "",
        "| Value | How it is calculated |",
        "|---|---|",
    ]
    parts += [f"| {name} | {how} |" for name, how in CALCULATED]
    parts += [
        "",
        "## Rules in the database and rules in Python",
        "",
        "The constraints above are the **second line of defence**: even a bug in our Python code cannot save a trip with zero seats "
        "or a rating of 9. The first line is the validation in forms and services (`rides/services/`, described in `docs/RULES.md`), "
        "which gives the user a friendly message before the database is ever asked.",
        "",
        "## What changed from the first draft",
        "",
    ]
    parts += [f"- {item}" for item in SCHEMA_HISTORY]
    parts += [
        "",
        "## See it yourself",
        "",
        "```",
        "python manage.py sqlmigrate rides 0001      the SQL that creates the tables",
        "python manage.py shell                      then:  print(Trip.objects.search('bish').sorted_by('cheapest').query)",
        "python tools/gen_data_model.py --check      is this document up to date?",
        "```",
        "",
    ]
    return "\n".join(parts)


def main():
    docs = BACKEND / "docs"
    document = build()
    target = docs / "DATA_MODEL.md"
    if "--check" in sys.argv:
        current = target.read_text(encoding="utf-8") if target.exists() else ""
        if current.replace("\r\n", "\n") != document:
            print("docs/DATA_MODEL.md is out of date. Run:  python tools/gen_data_model.py")
            sys.exit(1)
        print("docs/DATA_MODEL.md is up to date.")
        return
    (docs / "images").mkdir(parents=True, exist_ok=True)
    target.write_text(document, encoding="utf-8", newline="\n")
    (docs / "images" / "erd.dot").write_text(dot(), encoding="utf-8", newline="\n")
    if shutil.which("dot"):
        subprocess.run(["dot", "-Tpng", "-Gdpi=130", str(docs / "images" / "erd.dot"), "-o", str(docs / "images" / "erd.png")], check=True)
        print("wrote docs/DATA_MODEL.md, docs/images/erd.dot and docs/images/erd.png")
    else:
        print("wrote docs/DATA_MODEL.md and docs/images/erd.dot (install Graphviz to also draw erd.png)")


if __name__ == "__main__":
    main()
