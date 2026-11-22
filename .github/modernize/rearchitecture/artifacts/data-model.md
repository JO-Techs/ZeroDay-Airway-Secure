# Data Model

## Existing reference entities

### User
- Collection: `users`
- Fields: username, email, plaintext password, role, loyaltyTier, miles, avatarUrl, createdAt.
- Relationships: owns bookings; creates reviews; may hold an avatar.

### Flight
- Collection: `flights`
- Fields: flightNumber, origin, destination, departTime, arriveTime, price, seatsAvailable, aircraft.
- Identity: MongoDB `_id`.
- Relationships: referenced by bookings and reviews.

### Booking
- Collection: `bookings`
- Fields: userId, flightId, bookingCode, passengers, totalPrice, status, createdAt.
- Relationships: many bookings belong to one user; each booking references one flight.
- Key behavior: owner identity is part of the record and must remain an authorization invariant.

### Review
- Collection: `reviews`
- Fields: flightId, userId, username, rating, text body, createdAt.
- Relationships: one flight and one user per review.

### Passenger
- Embedded in a booking: name, passport, seat.

### Stored files
- Avatar uploads live under `uploads/avatars/`; boarding-pass query identifies a filename under `uploads/boarding-passes/`.
- No database entity for file records is shown in seed data.

## Key entities summary

1. User — account, role, loyalty, avatar, and ownership anchor.
2. Flight — searchable inventory and booking target.
3. Booking — owner, flight, passengers, price, status, and boarding-pass anchor.
4. Review — user/flight feedback.
5. Passenger — embedded booking data.

No target schema redesign is committed here; DBA owns the Django relational/UUID constraints after this evidence.
