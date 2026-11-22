# FastAPI Service Design

## 1. System Overview

| Area | Design |
| --- | --- |
| Client communication | Clients send events to the service over HTTPS. All data transmission uses TLS. |
| Event storage | Events are persisted in SQL Server. |
| Background processing | Background tasks handle external notifications, data aggregation, and report generation and export. |
| Live updates | WebSockets push status changes to connected clients. Messages include an event cursor so reconnecting clients can retrieve missed events. |
| Object storage | Stores authorized samples, user-specific versioned models, and reports with limited retention periods. |
| Video privacy | Raw video recordings remain on the user's device by default. |
| Separate service modules | Translation, personalized model training, device token registration, and reminder scheduling are handled by separate modules. |
| Model consent and rollback | Consent is reviewed before training begins and again before a model is published. Previous model versions are retained to support rollback. |

## 2. Interface Contract

All HTTP endpoints use the unified `/v1` prefix.

| Method and Path | Request / Response | Permission |
| --- | --- | --- |
| `POST /auth/otp`<br>`POST /auth/verify`<br>`POST /auth/refresh` | Phone number, single-use verification code (OTP), or refresh token. Apply rate limiting and enforce one-time OTP use. Issue a short-lived access token after verification. | OTP rate limiting and one-time use. |
| `GET /patients/{id}`<br>`PATCH /patients/{id}` | Retrieve profile and version. Updates include the expected version; return HTTP `409` on conflict. | Patient and authorized caregiver; doctors have authorized read-only access. |
| `POST /patients/{id}/consents` | Purpose of consent, authorization or withdrawal, representative's legal basis, and effective date/time. | Patient or verified legal guardian. |
| `POST /patients/{id}/events` | Batch device events; return an accepted, duplicate, or validation-failed status for each event. | Registered device or authorized member. |
| `POST /patients/{id}/alerts` | Device-generated `alertId`, reason, occurrence time, optional location and location timestamp; return alert status. | Patient or registered device. |
| `POST /alerts/{id}/acknowledge`<br>`POST /alerts/{id}/resolve` | Action ID, remarks, and false-alarm indicator; return the assigned caregiver and last updated time. | Associated caregivers. |
| `GET /patients/{id}/status` | Latest patient status and source timestamp. | Authorized members. |
| `GET /patients/{id}/events?after={cursor}` | Cursor-based event pagination for retrieving events after the supplied cursor. | Authorized members. |
| `WS /patients/{id}/live` | Authenticated subscription. Messages include an event cursor. | Verify the patient relationship on every subscription; disconnect access when authorization is revoked. |
| `GET /patients/{id}/progress` | Start date, end date, and aggregation interval. Return baseline, numerator, denominator, missing data, and measured changes. | Patient and authorized members. |
| `POST /patients/{id}/notes` | Therapy note. | Associated doctors. |
| `POST /patients/{id}/reports` | Report date range; start report generation and return HTTP `202` with a task ID. | Associated doctors. |
| `GET /reports/{id}` | Report task status or a temporary download URL. | Recheck that the requesting user still has valid authorization. |

| Related feature | Design |
| --- | --- |
| Chat replies | Store replies as communication events and distribute them through subscriptions. |

## 3. SQL Server Data Model

The `Account` and `Patient` entities are maintained separately.

### Core entities

| Entity | Fields / purpose |
| --- | --- |
| `Account` | Account identity, maintained separately from patient records. |
| `Patient` | Patient identity and profile, maintained separately from account records. |
| `PatientMember` | `patientId`, `accountId`, `role`, `scope`, and `validUntil`. Represents the many-to-many relationship between patients and caregivers or other authorized members. |
| `Consent` | Purpose of consent, authorizing person, grant timestamp, and withdrawal timestamp. |
| `MedicalHistory` | Medical history associated with a patient. |
| `EmergencyContact` | Emergency contact information associated with a patient. |
| `Hospital` | Hospital information associated with a patient. |
| `Device` | Device ownership, last online timestamp, and push notification token. |

### Event entity

| Field / rule | Description |
| --- | --- |
| `UUID` | Unique event identifier. |
| `patientId` | Patient associated with the event. |
| `deviceId` | Device that generated the event. |
| `deviceSequence` | Device sequence number used for ordering and duplicate prevention. |
| `occurredAt` | Original time the event occurred. |
| `receivedAt` | Time the server received the event. |
| `kind` | Event category. |
| `schemaVersion` | Version of the event payload schema. |
| `payload` | Content validated according to event type. Depending on category, may contain text, language, confidence score, candidate predictions, confirmation, and correction fields. |
| Duplicate constraint | Enforce a unique constraint on `(deviceId, deviceSequence)` to prevent duplicate event processing. |
| Timeline index | Index `(patientId, occurredAt)` for efficient timeline queries. |
| Corrections | Store a correction as a new record that references the original event; do not overwrite the original. |

### Additional entities

| Entity | Purpose |
| --- | --- |
| `Baseline` | Stores initial reference measurements for comparison. |
| `DailyMetric` | Stores daily aggregated performance and activity metrics. |
| `TherapyNote` | Stores therapy and treatment records. |
| `ReportJob` | Manages report-generation tasks. |
| `ModelVersion` | Tracks AI model versions and updates. |
| `Reminder` | Manages scheduled reminders. |
| `AuditEntry` | Maintains records of user activities and system access. |

## 4. Alerts and Notifications

| Entity | Responsibility / data |
| --- | --- |
| `Alert` | Records the complete alert lifecycle, including triggering, cancellation, acknowledgment, and closure. |
| `Delivery` | Independently tracks notification delivery for each contact and communication channel. Stores contact information, channel, delivery-attempt count, provider acknowledgment or receipt, and delivery errors. |
| `Outbox` | Stores a notification work item in the same database transaction that creates the alert. |

### Alert processing workflow

| Step | Action |
| --- | --- |
| 1 | Create the alert and write an Outbox record within the same database transaction. |
| 2 | A background worker sends a push notification. |
| 3 | Send an SMS afterward when required by the contact's notification preferences. |
| 4 | If location information is unavailable, still send the alert reason and occurrence timestamp. |
| 5 | Treat provider acknowledgment only as confirmation of the communication channel's status. It does not guarantee that the recipient read or acted on the notification. |
| 6 | If no caregiver acknowledges the alert within the configured timeout, escalate it to the next contact. |
| 7 | Configure optional phone calls and hospital notifications separately. |

### Acknowledgment and offline synchronization

| Situation | Required behavior |
| --- | --- |
| Simultaneous acknowledgments | Perform acknowledgment with a conditional database update so only one state transition succeeds. Subsequent requests return the identity of the caregiver who already acknowledged the alert. |
| Offline event storage | Store events transactionally in SQLite on the device. |
| Reconnection | Replay events in device sequence order and preserve original event occurrence timestamps. |
| Alert triggered and cancelled offline | Synchronize the complete alert lifecycle. The server merges the lifecycle before deciding whether to send a notification. |
| Notification retry | Reuse the same delivery key to prevent duplicate notifications. |
| Uncertain provider result | Check the provider's delivery receipt before retrying. |
| Consent revoked | Prevent synchronization of data associated with the revoked purpose. |

## 5. Acceptance Testing

These scenarios must pass before deployment approval.

| Test scenario | Expected result |
| --- | --- |
| Two caregivers acknowledge the same alert simultaneously. | Only one state transition occurs. |
| The same alert is submitted multiple times. | Only one alert record is created. |
| A user attempts to access another patient's data. | Access is denied. |
| A user with revoked permissions attempts to subscribe to a WebSocket connection. | The subscription is rejected or disconnected. |
| A device disconnects and reconnects. | All missed messages are retrieved using cursor-based synchronization. |
| Baseline data is unavailable. | The system returns the reason for the missing data. |
| A user attempts to download a report. | Patient authorization is verified again before download. |

## 6. Security and Data Privacy

| Requirement | Expected behavior |
| --- | --- |
| Encryption at rest | Encrypt sensitive fields at rest. |
| Secure transmission | Use TLS for all data transmission. |
| Export and deletion | Cover object storage and derived datasets in data exports and deletion operations. |
| Audit records | Retain the identity of the person performing the operation, timestamp, and purpose of access. |
| Authorization | Verify access permissions before allowing sensitive operations. |
| Consent revocation | Enforce revoked consent across relevant services and data-processing workflows. |
