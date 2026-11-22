# Flutter Client

Android-first, with shared business state and components for iOS. The app uses bottom navigation on phones and a sidebar on tablets; for patients, the assistance entry point is retained on every page. The home page layout is arranged from top to bottom as connection and camera status, preview, gesture and emotion signals, and a quick-action area.

| Role / Page | Primary Actions | Feedback and Recovery |
|---|---|---|
| Registration Wizard | Phone verification, patient profile, medical history, contacts, doctor connection, itemized consent, calibration, and baseline | Filling out can be paused and resumed; if camera access is denied, enter the phrase board; minors’ consent must include guardian authorization |
| Patient / Communication | Choose lip reading or gesture input, tap on phrases such as drinking water, switch languages, and receive text replies | Candidates awaiting confirmation can be reselected or skipped; confirmed text enters the subtitles; use phrase-based fallback first when offline |
| Patient / Emotion and Gesture | Manually report feelings, view recent records, record custom actions, and set dwell time | Clearly distinguish recognition suggestions from self-reported information; if calibration fails, retry or switch input methods |
| Patient / Progress and Settings | View daily, weekly, and monthly records, adjust font, sound, thresholds, privacy, and contacts | If no baseline exists, prompt the user to create one first; revoke a permission item to disable the corresponding processing |
| Caregiver / Patient Status | View recent messages, activity, battery level, location, reminders, and assistance requests | Show update time; the caregiver can confirm takeover, contact the patient, record the handling result, or report an incorrect alert |
| Doctor / Patient Details | Enter from the authorized patient list, view the emotion timeline, compare before-and-after treatment, write follow-up notes, and export reports | The comparison area displays the date, valid count, and missing measurements; the report can continue exporting while the user navigates away |

## Communication and Alert Interactions

Camera → local MediaPipe features → TFLite classification → candidate confirmation → subtitles, translation, and speech output → SQLite event queue. When the camera is active, display a persistent status indicator. When speech is unavailable for a target language, retain text and subtitles as the fallback.

When a fall or prolonged inactivity is suspected, first display “Are you okay?”, with large buttons and personalized blink or switch inputs. Confirmation duration can be extended according to the user’s response ability. Direct assistance requests provide immediate on-device visual, audible, and vibration feedback.

## Accessibility Acceptance Criteria

Buttons must be at least 56 dp, with text displayed alongside icons. Screen-reader reading order must follow the visual order. Scanning navigation can be paused, and dwell time can be adjusted. One switch should be able to complete phrase selection, confirmation, and cancellation. Large text must remain usable in landscape mode.