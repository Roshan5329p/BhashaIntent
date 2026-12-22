"""Generate natural goal-based scenario cards for human speech recording.

Creates:
- data/scenario_cards.json
- docs/scenario_cards.md (including speaker consent log template)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parent.parent


def build_scenario_cards() -> list[dict[str, Any]]:
    cards: list[dict[str, Any]] = [
        # --- hi-en (13 cards) ---
        {
            "scenario_id": "SC-01",
            "language_pair": "hi-en",
            "title": "Check Electricity Bill (Clean)",
            "goal": "Ask the assistant to check your current electricity bill. Speak naturally in Hinglish.",
            "fictional_details": {"service": "electricity", "consumer_id": "004521"},
            "expected_intent": "CHECK_BILL",
            "expected_status": "ready",
            "condition": "clean",
            "edge_case_tags": ["leading_zero"],
        },
        {
            "scenario_id": "SC-02",
            "language_pair": "hi-en",
            "title": "Pay Water Bill with Leading Zeros",
            "goal": "Ask to pay your water bill and read out your consumer number digit by digit, including leading zeros.",
            "fictional_details": {"service": "water", "consumer_id": "000819"},
            "expected_intent": "PAY_BILL",
            "expected_status": "confirm",
            "condition": "clean",
            "edge_case_tags": ["leading_zero", "spoken_digits"],
        },
        {
            "scenario_id": "SC-03",
            "language_pair": "hi-en",
            "title": "Negation: Check Only, Do Not Pay",
            "goal": "Tell the assistant NOT to pay your electricity bill right now—you only want to check the amount.",
            "fictional_details": {"service": "electricity", "negated_action": "PAY_BILL"},
            "expected_intent": "CHECK_BILL",
            "expected_status": "ready",
            "condition": "clean",
            "edge_case_tags": ["negation"],
        },
        {
            "scenario_id": "SC-04",
            "language_pair": "hi-en",
            "title": "Complaint with Fault Negation ('nahi aa raha')",
            "goal": "Report that water has not been coming to your area since morning, and ask to register a complaint.",
            "fictional_details": {"complaint_category": "water_supply", "location": "Sector 14"},
            "expected_intent": "REGISTER_COMPLAINT",
            "expected_status": "confirm",
            "condition": "noisy_fan",
            "edge_case_tags": ["fault_not_negation", "noisy"],
        },
        {
            "scenario_id": "SC-05",
            "language_pair": "hi-en",
            "title": "Book Appointment with Self-Correction",
            "goal": "Start booking a gas service appointment for tomorrow, then correct yourself and ask for next Monday instead.",
            "fictional_details": {"service": "gas", "initial_date": "tomorrow", "corrected_date": "next Monday"},
            "expected_intent": "BOOK_APPOINTMENT",
            "expected_status": "confirm",
            "condition": "clean",
            "edge_case_tags": ["self_correction"],
        },
        {
            "scenario_id": "SC-06",
            "language_pair": "hi-en",
            "title": "Check Application Status (Noisy Traffic)",
            "goal": "Ask for the status of your submitted application using its alphanumeric ID while background traffic noise is present.",
            "fictional_details": {"application_id": "APP-0042"},
            "expected_intent": "CHECK_APPLICATION_STATUS",
            "expected_status": "ready",
            "condition": "noisy_traffic",
            "edge_case_tags": ["leading_zero", "noisy"],
        },
        {
            "scenario_id": "SC-07",
            "language_pair": "hi-en",
            "title": "Cancel Appointment by ID",
            "goal": "Cancel your upcoming service center appointment using your appointment ID.",
            "fictional_details": {"appointment_id": "APT-009"},
            "expected_intent": "CANCEL_APPOINTMENT",
            "expected_status": "confirm",
            "condition": "clean",
            "edge_case_tags": ["leading_zero"],
        },
        {
            "scenario_id": "SC-08",
            "language_pair": "hi-en",
            "title": "Find Nearest Office (Missing Location -> Clarify)",
            "goal": "Ask where the nearest property tax office is, WITHOUT mentioning your area or locality.",
            "fictional_details": {"service": "property_tax"},
            "expected_intent": "FIND_OFFICE",
            "expected_status": "clarify",
            "condition": "clean",
            "edge_case_tags": ["missing_slot", "clarify"],
        },
        {
            "scenario_id": "SC-09",
            "language_pair": "hi-en",
            "title": "Ambiguous Date 'kal' (-> Clarify)",
            "goal": "Ask to book an electricity appointment for 'kal' without specifying whether you mean yesterday or tomorrow.",
            "fictional_details": {"service": "electricity", "date_phrase": "kal"},
            "expected_intent": "BOOK_APPOINTMENT",
            "expected_status": "clarify",
            "condition": "clean",
            "edge_case_tags": ["ambiguous_date", "clarify"],
        },
        {
            "scenario_id": "SC-10",
            "language_pair": "hi-en",
            "title": "Pay Bill Missing Consumer ID (-> Clarify)",
            "goal": "Ask to pay your gas bill without giving your consumer number.",
            "fictional_details": {"service": "gas"},
            "expected_intent": "PAY_BILL",
            "expected_status": "clarify",
            "condition": "noisy_fan",
            "edge_case_tags": ["missing_slot", "clarify", "noisy"],
        },
        {
            "scenario_id": "SC-11",
            "language_pair": "hi-en",
            "title": "Hard Negative: Why is Bill High? (Unsupported)",
            "goal": "Ask why your electricity bill was so high this month and what the per-unit tariff is.",
            "fictional_details": {},
            "expected_intent": "UNKNOWN",
            "expected_status": "unknown",
            "condition": "clean",
            "edge_case_tags": ["unsupported", "hard_negative"],
        },
        {
            "scenario_id": "SC-12",
            "language_pair": "hi-en",
            "title": "Out-of-Scope: Weather & Small Talk (Unsupported)",
            "goal": "Greet the assistant and ask if it will rain in Delhi today.",
            "fictional_details": {},
            "expected_intent": "UNKNOWN",
            "expected_status": "unknown",
            "condition": "clean",
            "edge_case_tags": ["unsupported"],
        },
        {
            "scenario_id": "SC-13",
            "language_pair": "hi-en",
            "title": "Ask for Help / Supported Actions",
            "goal": "Ask the assistant what services and commands it supports.",
            "fictional_details": {},
            "expected_intent": "HELP",
            "expected_status": "ready",
            "condition": "far_mic",
            "edge_case_tags": ["noisy"],
        },
        # --- te-en (13 cards) ---
        {
            "scenario_id": "SC-14",
            "language_pair": "te-en",
            "title": "Check Water Bill (Clean)",
            "goal": "Ask the assistant to check your water bill amount in natural Tenglish.",
            "fictional_details": {"service": "water", "consumer_id": "007312"},
            "expected_intent": "CHECK_BILL",
            "expected_status": "ready",
            "condition": "clean",
            "edge_case_tags": ["leading_zero"],
        },
        {
            "scenario_id": "SC-15",
            "language_pair": "te-en",
            "title": "Pay Property Tax with Spoken Leading Zeros",
            "goal": "Ask to pay your property tax (inti pannu) and say your consumer number using spoken words with leading zeros.",
            "fictional_details": {"service": "property_tax", "consumer_id": "003410"},
            "expected_intent": "PAY_BILL",
            "expected_status": "confirm",
            "condition": "clean",
            "edge_case_tags": ["leading_zero", "spoken_digits"],
        },
        {
            "scenario_id": "SC-16",
            "language_pair": "te-en",
            "title": "Negation: Do Not Cancel, Just Check",
            "goal": "Tell the assistant not to pay the electricity bill ('pay cheyyoddu'), just check how much it is.",
            "fictional_details": {"service": "electricity", "negated_action": "PAY_BILL"},
            "expected_intent": "CHECK_BILL",
            "expected_status": "ready",
            "condition": "clean",
            "edge_case_tags": ["negation"],
        },
        {
            "scenario_id": "SC-17",
            "language_pair": "te-en",
            "title": "Power Outage Complaint ('current ravatledu')",
            "goal": "Report that there is no power in Madhapur since morning and register a complaint.",
            "fictional_details": {"complaint_category": "power_outage", "location": "Madhapur"},
            "expected_intent": "REGISTER_COMPLAINT",
            "expected_status": "confirm",
            "condition": "noisy_fan",
            "edge_case_tags": ["fault_not_negation", "noisy"],
        },
        {
            "scenario_id": "SC-18",
            "language_pair": "te-en",
            "title": "Streetlight Complaint with Self-Correction",
            "goal": "Start reporting a garbage issue in Banjara Hills, then correct yourself to say it's actually a broken streetlight.",
            "fictional_details": {"complaint_category": "streetlight", "location": "Banjara Hills"},
            "expected_intent": "REGISTER_COMPLAINT",
            "expected_status": "confirm",
            "condition": "clean",
            "edge_case_tags": ["self_correction"],
        },
        {
            "scenario_id": "SC-19",
            "language_pair": "te-en",
            "title": "Book Appointment (Noisy Traffic)",
            "goal": "Book a water service appointment for day after tomorrow ('ellundi') while there is background street noise.",
            "fictional_details": {"service": "water", "date_phrase": "ellundi"},
            "expected_intent": "BOOK_APPOINTMENT",
            "expected_status": "confirm",
            "condition": "noisy_traffic",
            "edge_case_tags": ["noisy"],
        },
        {
            "scenario_id": "SC-20",
            "language_pair": "te-en",
            "title": "Check Application Status",
            "goal": "Check the status of your pending application using the fictional ID.",
            "fictional_details": {"application_id": "APP-0198"},
            "expected_intent": "CHECK_APPLICATION_STATUS",
            "expected_status": "ready",
            "condition": "clean",
            "edge_case_tags": ["leading_zero"],
        },
        {
            "scenario_id": "SC-21",
            "language_pair": "te-en",
            "title": "Cancel Appointment Missing ID & Date (-> Clarify)",
            "goal": "Ask to cancel your appointment without giving either the appointment ID or the date.",
            "fictional_details": {},
            "expected_intent": "CANCEL_APPOINTMENT",
            "expected_status": "clarify",
            "condition": "clean",
            "edge_case_tags": ["missing_slot", "clarify"],
        },
        {
            "scenario_id": "SC-22",
            "language_pair": "te-en",
            "title": "Find Nearest Office in Gachibowli",
            "goal": "Ask for the nearest electricity service office in Gachibowli.",
            "fictional_details": {"service": "electricity", "location": "Gachibowli"},
            "expected_intent": "FIND_OFFICE",
            "expected_status": "ready",
            "condition": "fast_speech",
            "edge_case_tags": [],
        },
        {
            "scenario_id": "SC-23",
            "language_pair": "te-en",
            "title": "Check Bill Missing Service (-> Clarify)",
            "goal": "Ask to check your bill amount without mentioning which utility (electricity, water, gas, or property tax).",
            "fictional_details": {},
            "expected_intent": "CHECK_BILL",
            "expected_status": "clarify",
            "condition": "clean",
            "edge_case_tags": ["missing_slot", "clarify"],
        },
        {
            "scenario_id": "SC-24",
            "language_pair": "te-en",
            "title": "Hard Negative: Office Timings Question (Unsupported)",
            "goal": "Ask what time the municipal service office opens and closes.",
            "fictional_details": {},
            "expected_intent": "UNKNOWN",
            "expected_status": "unknown",
            "condition": "clean",
            "edge_case_tags": ["unsupported", "hard_negative"],
        },
        {
            "scenario_id": "SC-25",
            "language_pair": "te-en",
            "title": "Out-of-Scope: Train Ticket / Biryani (Unsupported)",
            "goal": "Ask the assistant to book a train ticket to Vijayawada.",
            "fictional_details": {},
            "expected_intent": "UNKNOWN",
            "expected_status": "unknown",
            "condition": "noisy_fan",
            "edge_case_tags": ["unsupported", "noisy"],
        },
        {
            "scenario_id": "SC-26",
            "language_pair": "te-en",
            "title": "Ask for Help / Capabilities",
            "goal": "Ask the assistant in Tenglish what tasks it can help you with.",
            "fictional_details": {},
            "expected_intent": "HELP",
            "expected_status": "ready",
            "condition": "clean",
            "edge_case_tags": [],
        },
    ]
    return cards


def render_markdown(cards: list[dict[str, Any]]) -> str:
    total = len(cards)
    clarify_or_unknown = sum(
        1 for c in cards if c["expected_status"] in {"clarify", "unknown"}
    )
    pct = (clarify_or_unknown / total) * 100.0 if total else 0.0

    lines: list[str] = [
        "# BhashaIntent Recording Scenario Cards",
        "",
        "These scenario cards provide **natural task goals and fictional details** for speakers.",
        "Speakers should **NOT** read a fixed script word-for-word; they should express the goal naturally in their own code-mixed Hinglish (`hi-en`) or Tenglish (`te-en`).",
        "",
        f"- **Total cards**: {total} ({sum(1 for c in cards if c['language_pair'] == 'hi-en')} `hi-en`, {sum(1 for c in cards if c['language_pair'] == 'te-en')} `te-en`)",
        f"- **Unsupported / Clarify cases**: {clarify_or_unknown} / {total} ({pct:.1f}%)",
        "",
        "## Scenario Cards",
        "",
        "| ID | Lang | Title | Goal | Fictional Details | Expected Intent | Expected Status | Condition | Tags |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for c in cards:
        details_str = ", ".join(f"`{k}={v}`" for k, v in c["fictional_details"].items()) or "—"
        tags_str = ", ".join(f"`{t}`" for t in c["edge_case_tags"]) or "—"
        lines.append(
            f"| {c['scenario_id']} | `{c['language_pair']}` | {c['title']} | {c['goal']} | {details_str} | `{c['expected_intent']}` | `{c['expected_status']}` | `{c['condition']}` | {tags_str} |"
        )

    lines.extend(
        [
            "",
            "## Speaker Consent Log",
            "",
            "> **Privacy Rule (`AGENTS.md` #7):** Publish voice recordings only with explicit permission (`consent_public: true`).",
            "> Never commit private audio recordings to git.",
            "",
            "| Speaker ID | Language Pair | Recording Conditions | Scenario IDs Covered | `consent_public` | Recorded Date | Notes |",
            "|---|---|---|---|---|---|---|",
            "| `SPK-01` | `hi-en` | `pending` | — | `false` | `pending` | Template row — fill before publishing any clip |",
            "| `SPK-02` | `te-en` | `pending` | — | `false` | `pending` | Template row — fill before publishing any clip |",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    cards = build_scenario_cards()
    data_out = _REPO_ROOT / "data" / "scenario_cards.json"
    docs_out = _REPO_ROOT / "docs" / "scenario_cards.md"

    data_out.parent.mkdir(parents=True, exist_ok=True)
    docs_out.parent.mkdir(parents=True, exist_ok=True)

    with data_out.open("w", encoding="utf-8") as fh:
        json.dump(cards, fh, indent=2, ensure_ascii=False)

    with docs_out.open("w", encoding="utf-8") as fh:
        fh.write(render_markdown(cards))

    print(f"Wrote {len(cards)} scenario cards to {data_out} and {docs_out}")


if __name__ == "__main__":
    main()
