# Test plan

The course document lists 8 scenarios every project must test. This file says which tests prove each one.
Every name below is a real test. Run one with
`python manage.py test <name>`, or run everything with `python tools/check.py` (both from the `ShareRideBack` folder).

- **Targets:** at least 50 tests, all passing, and migrations in sync with the models.
- **See all test names:** `python tools/list_tests.py --ids`
- **Owners:** DB = data model and queries, BE1 = trips and accounts pages, BE2 = booking, pricing and review rules.
  Rows marked **TODO** are for the owner to fill in with names from `tools/list_tests.py`.

| # | Required scenario | DB tests | BE1 | BE2 | Status |
|---|---|---|---|---|---|
| 1 | A valid record can be created and retrieved | 5 | TODO | TODO | in progress |
| 2 | Existing records can be updated and deleted by authorized users | 3 | TODO | TODO | in progress |
| 3 | Invalid form submissions produce validation errors | 3 | TODO | TODO | in progress |
| 4 | Unauthenticated users cannot access restricted operations | 2 | TODO | TODO | in progress |
| 5 | Business rules prevent invalid operations | 6 | n/a | TODO | in progress |
| 6 | Related objects are stored and retrieved correctly | 6 | n/a | n/a | covered |
| 7 | Search or filtering returns the expected results | 19 | TODO | n/a | in progress |
| 8 | The core OOP methods produce the expected behavior | 6 | n/a | TODO | in progress |

## 1. A valid record can be created and retrieved

DB:
- `tests.test_models.UserModelTests.test_role_defaults_to_passenger_and_helpers_follow_the_role`
- `tests.test_models.TripModelTests.test_a_valid_trip_is_stored_and_retrieved_with_all_its_values`
- `tests.test_models.BookingModelTests.test_defaults`
- `tests.test_models.ReviewModelTests.test_a_review_is_stored_and_reachable_from_its_booking`
- `tests.test_seed_demo.SeedDemoTests.test_it_creates_users_trips_bookings_and_reviews`

BE1: TODO (create a trip through the form and read it on the detail page; register a user).
BE2: TODO (create a booking and a review through the service).

## 2. Existing records can be updated and deleted by authorized users

DB:
- `tests.test_models.RelationsAndInheritanceTests.test_updated_at_moves_forward_when_a_row_is_saved`
- `tests.test_models.ReviewModelTests.test_deleting_a_trip_removes_its_bookings_and_reviews`
- `tests.test_admin.AdminTests.test_ordinary_users_cannot_open_the_admin`

BE1: TODO (owner edits and deletes a trip; another driver gets 403).
BE2: TODO (passenger cancels own booking; driver cancels a trip).

## 3. Invalid form submissions produce validation errors

DB (model-level validation, which forms reuse):
- `tests.test_models.TripModelTests.test_same_departure_and_destination_is_invalid_whatever_the_case_or_spaces`
- `tests.test_models.TripModelTests.test_validators_reject_nonsense_values`
- `tests.test_review_templates.ReviewTemplateTests.test_review_form_page_shows_validation_errors_next_to_the_fields`

BE1: TODO (past departure, seats below booked, duplicate username, password mismatch).
BE2: TODO (review rating out of range, zero seats).

## 4. Unauthenticated users cannot access restricted operations

DB:
- `tests.test_admin.AdminTests.test_visitors_who_are_not_logged_in_are_sent_to_the_admin_login`
- `tests.test_admin.AdminTests.test_ordinary_users_cannot_open_the_admin`

BE1: TODO (anonymous is redirected to login on create, edit, delete and my trips; passengers get 403).
BE2: TODO (anonymous cannot book, cancel or review).

## 5. Business rules prevent invalid operations

DB (rules the database itself enforces):
- `tests.test_models.TripModelTests.test_the_database_itself_refuses_zero_seats_and_zero_price`
- `tests.test_models.BookingModelTests.test_the_database_refuses_zero_seats`
- `tests.test_models.BookingModelTests.test_a_passenger_cannot_have_two_confirmed_bookings_on_one_trip`
- `tests.test_models.BookingModelTests.test_after_cancelling_the_same_passenger_can_book_again`
- `tests.test_models.ReviewModelTests.test_the_database_refuses_ratings_outside_1_to_5`
- `tests.test_models.ReviewModelTests.test_one_booking_can_have_only_one_review`

BE2: TODO (seat limit, own trip, duplicate, past or cancelled trip, passengers only, trip with bookings cannot be deleted, review rules).

## 6. Related objects are stored and retrieved correctly

DB:
- `tests.test_models.RelationsAndInheritanceTests.test_related_names_the_rest_of_the_team_relies_on`
- `tests.test_list_queries.TripListQueryTests.test_the_numbers_are_the_same_with_and_without_the_shortcut`
- `tests.test_list_queries.TripListQueryTests.test_booked_seats_are_not_multiplied_by_the_rating_joins`
- `tests.test_querysets.WithRatingTests.test_reviews_of_all_the_drivers_trips_count_but_other_drivers_do_not`
- `tests.test_review_queries.ReviewQuerySetTests.test_for_driver_returns_the_reviews_from_all_of_that_drivers_trips_only`
- `tests.test_admin.AdminTests.test_the_trip_page_lists_its_bookings_read_only`

## 7. Search or filtering returns the expected results

DB (the query methods): the whole classes
- `tests.test_querysets.SearchTests` (11 tests: from, to, date, case-insensitive, Cyrillic, combined, empty)
- `tests.test_querysets.SortedByTests` (8 tests: earliest, cheapest, best rated with unrated last)

BE1: TODO (the search form and URL parameters on the trip list page).

## 8. The core OOP methods produce the expected behavior

DB (inheritance and encapsulation):
- `tests.test_models.RelationsAndInheritanceTests.test_trip_booking_and_review_all_get_timestamps_from_the_abstract_base`
- `tests.test_models.RelationsAndInheritanceTests.test_the_abstract_base_class_has_no_table_of_its_own`
- `tests.test_trip_properties.TripSeatTests.test_free_seats_follow_a_cancellation_immediately`
- `tests.test_trip_properties.TripSeatTests.test_seat_numbers_are_not_database_columns`
- `tests.test_querysets.WithRatingTests.test_calling_it_twice_is_safe`
- `tests.test_models.BookingModelTests.test_can_be_reviewed_follows_status_departure_and_existing_review`

BE2: TODO (abstract pricing strategy cannot be instantiated; both strategies; a new strategy needs no service change).
