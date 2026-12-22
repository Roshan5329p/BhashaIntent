# BhashaIntent Recording Scenario Cards

These scenario cards provide **natural task goals and fictional details** for speakers.
Speakers should **NOT** read a fixed script word-for-word; they should express the goal naturally in their own code-mixed Hinglish (`hi-en`) or Tenglish (`te-en`).

- **Total cards**: 26 (13 `hi-en`, 13 `te-en`)
- **Unsupported / Clarify cases**: 9 / 26 (34.6%)

## Scenario Cards

| ID | Lang | Title | Goal | Fictional Details | Expected Intent | Expected Status | Condition | Tags |
|---|---|---|---|---|---|---|---|---|
| SC-01 | `hi-en` | Check Electricity Bill (Clean) | Ask the assistant to check your current electricity bill. Speak naturally in Hinglish. | `service=electricity`, `consumer_id=004521` | `CHECK_BILL` | `ready` | `clean` | `leading_zero` |
| SC-02 | `hi-en` | Pay Water Bill with Leading Zeros | Ask to pay your water bill and read out your consumer number digit by digit, including leading zeros. | `service=water`, `consumer_id=000819` | `PAY_BILL` | `confirm` | `clean` | `leading_zero`, `spoken_digits` |
| SC-03 | `hi-en` | Negation: Check Only, Do Not Pay | Tell the assistant NOT to pay your electricity bill right now—you only want to check the amount. | `service=electricity`, `negated_action=PAY_BILL` | `CHECK_BILL` | `ready` | `clean` | `negation` |
| SC-04 | `hi-en` | Complaint with Fault Negation ('nahi aa raha') | Report that water has not been coming to your area since morning, and ask to register a complaint. | `complaint_category=water_supply`, `location=Sector 14` | `REGISTER_COMPLAINT` | `confirm` | `noisy_fan` | `fault_not_negation`, `noisy` |
| SC-05 | `hi-en` | Book Appointment with Self-Correction | Start booking a gas service appointment for tomorrow, then correct yourself and ask for next Monday instead. | `service=gas`, `initial_date=tomorrow`, `corrected_date=next Monday` | `BOOK_APPOINTMENT` | `confirm` | `clean` | `self_correction` |
| SC-06 | `hi-en` | Check Application Status (Noisy Traffic) | Ask for the status of your submitted application using its alphanumeric ID while background traffic noise is present. | `application_id=APP-0042` | `CHECK_APPLICATION_STATUS` | `ready` | `noisy_traffic` | `leading_zero`, `noisy` |
| SC-07 | `hi-en` | Cancel Appointment by ID | Cancel your upcoming service center appointment using your appointment ID. | `appointment_id=APT-009` | `CANCEL_APPOINTMENT` | `confirm` | `clean` | `leading_zero` |
| SC-08 | `hi-en` | Find Nearest Office (Missing Location -> Clarify) | Ask where the nearest property tax office is, WITHOUT mentioning your area or locality. | `service=property_tax` | `FIND_OFFICE` | `clarify` | `clean` | `missing_slot`, `clarify` |
| SC-09 | `hi-en` | Ambiguous Date 'kal' (-> Clarify) | Ask to book an electricity appointment for 'kal' without specifying whether you mean yesterday or tomorrow. | `service=electricity`, `date_phrase=kal` | `BOOK_APPOINTMENT` | `clarify` | `clean` | `ambiguous_date`, `clarify` |
| SC-10 | `hi-en` | Pay Bill Missing Consumer ID (-> Clarify) | Ask to pay your gas bill without giving your consumer number. | `service=gas` | `PAY_BILL` | `clarify` | `noisy_fan` | `missing_slot`, `clarify`, `noisy` |
| SC-11 | `hi-en` | Hard Negative: Why is Bill High? (Unsupported) | Ask why your electricity bill was so high this month and what the per-unit tariff is. | — | `UNKNOWN` | `unknown` | `clean` | `unsupported`, `hard_negative` |
| SC-12 | `hi-en` | Out-of-Scope: Weather & Small Talk (Unsupported) | Greet the assistant and ask if it will rain in Delhi today. | — | `UNKNOWN` | `unknown` | `clean` | `unsupported` |
| SC-13 | `hi-en` | Ask for Help / Supported Actions | Ask the assistant what services and commands it supports. | — | `HELP` | `ready` | `far_mic` | `noisy` |
| SC-14 | `te-en` | Check Water Bill (Clean) | Ask the assistant to check your water bill amount in natural Tenglish. | `service=water`, `consumer_id=007312` | `CHECK_BILL` | `ready` | `clean` | `leading_zero` |
| SC-15 | `te-en` | Pay Property Tax with Spoken Leading Zeros | Ask to pay your property tax (inti pannu) and say your consumer number using spoken words with leading zeros. | `service=property_tax`, `consumer_id=003410` | `PAY_BILL` | `confirm` | `clean` | `leading_zero`, `spoken_digits` |
| SC-16 | `te-en` | Negation: Do Not Cancel, Just Check | Tell the assistant not to pay the electricity bill ('pay cheyyoddu'), just check how much it is. | `service=electricity`, `negated_action=PAY_BILL` | `CHECK_BILL` | `ready` | `clean` | `negation` |
| SC-17 | `te-en` | Power Outage Complaint ('current ravatledu') | Report that there is no power in Madhapur since morning and register a complaint. | `complaint_category=power_outage`, `location=Madhapur` | `REGISTER_COMPLAINT` | `confirm` | `noisy_fan` | `fault_not_negation`, `noisy` |
| SC-18 | `te-en` | Streetlight Complaint with Self-Correction | Start reporting a garbage issue in Banjara Hills, then correct yourself to say it's actually a broken streetlight. | `complaint_category=streetlight`, `location=Banjara Hills` | `REGISTER_COMPLAINT` | `confirm` | `clean` | `self_correction` |
| SC-19 | `te-en` | Book Appointment (Noisy Traffic) | Book a water service appointment for day after tomorrow ('ellundi') while there is background street noise. | `service=water`, `date_phrase=ellundi` | `BOOK_APPOINTMENT` | `confirm` | `noisy_traffic` | `noisy` |
| SC-20 | `te-en` | Check Application Status | Check the status of your pending application using the fictional ID. | `application_id=APP-0198` | `CHECK_APPLICATION_STATUS` | `ready` | `clean` | `leading_zero` |
| SC-21 | `te-en` | Cancel Appointment Missing ID & Date (-> Clarify) | Ask to cancel your appointment without giving either the appointment ID or the date. | — | `CANCEL_APPOINTMENT` | `clarify` | `clean` | `missing_slot`, `clarify` |
| SC-22 | `te-en` | Find Nearest Office in Gachibowli | Ask for the nearest electricity service office in Gachibowli. | `service=electricity`, `location=Gachibowli` | `FIND_OFFICE` | `ready` | `fast_speech` | — |
| SC-23 | `te-en` | Check Bill Missing Service (-> Clarify) | Ask to check your bill amount without mentioning which utility (electricity, water, gas, or property tax). | — | `CHECK_BILL` | `clarify` | `clean` | `missing_slot`, `clarify` |
| SC-24 | `te-en` | Hard Negative: Office Timings Question (Unsupported) | Ask what time the municipal service office opens and closes. | — | `UNKNOWN` | `unknown` | `clean` | `unsupported`, `hard_negative` |
| SC-25 | `te-en` | Out-of-Scope: Train Ticket / Biryani (Unsupported) | Ask the assistant to book a train ticket to Vijayawada. | — | `UNKNOWN` | `unknown` | `noisy_fan` | `unsupported`, `noisy` |
| SC-26 | `te-en` | Ask for Help / Capabilities | Ask the assistant in Tenglish what tasks it can help you with. | — | `HELP` | `ready` | `clean` | — |

## Speaker Consent Log

> **Privacy Rule (`AGENTS.md` #7):** Publish voice recordings only with explicit permission (`consent_public: true`).
> Never commit private audio recordings to git.

| Speaker ID | Language Pair | Recording Conditions | Scenario IDs Covered | `consent_public` | Recorded Date | Notes |
|---|---|---|---|---|---|---|
| `SPK-01` | `hi-en` | `pending` | — | `false` | `pending` | Template row — fill before publishing any clip |
| `SPK-02` | `te-en` | `pending` | — | `false` | `pending` | Template row — fill before publishing any clip |
