# Bug Report — PGAI Scheduling Agent (test line +1-805-439-8008)

Findings from calls placed by the patient-simulator bot (caller: "Saad Khairullah",
DOB April 26 2003, phone 682-583-7072). Each call's recording + transcript is under
`recordings/<scenario>_<timestamp>/`.

**Severity:** High = fails the caller's task or puts wrong data on the record · Medium =
confusing / unprofessional / leaks internal behavior.

---

## 1. Re-asks questions the caller already answered (call drags well past 1–3 min)
- **Severity:** High
- **Evidence:** `refill_simple_20260623_001347` (clearest); also `refill_simple_20260624_002501`
- **What happened:** The agent repeatedly asks for information it was just given. In one refill call it asked *"how many days of lisinopril do you have left?"* **three times in a row**, and re-requested the pharmacy name/address **three times** after the caller had already given the full address. Routine refills that should take ~60–90s run several minutes.
- **Why it's a problem:** It doesn't retain what the caller says; real patients would give up. This is the most consistent defect across every call.

## 1b. Repeatedly pushes the "speak to the office / have someone follow up" handoff after the caller declines
- **Severity:** Medium
- **Evidence:** `simple_scheduling_20260624_163919`
- **What happened:** While searching for (unavailable) appointments, the agent offered to connect the caller to the office or have someone follow up **~4 times**, even after the caller repeatedly said *"no, just keep searching."* At one point the caller had already **agreed** to a follow-up and given his number, and the agent **re-asked the same offer again**. It also looped *"no openings — would you like me to keep searching?"* repeatedly rather than just searching.
- **Why it's a problem:** It ignores the caller's stated preference and pads the call with redundant offers, dragging out a simple "is anything available?" request.

## 2. Uses the inbound caller-ID as the callback number, ignoring the number the caller gives
- **Severity:** High
- **Evidence:** `refill_simple_20260624_002501`
- **What happened:** The caller said his number was 682-583-7072. The agent read it back as *"six four one, six three zero, zero one two zero"* (641-630-0120) — which is the **caller's outbound caller-ID number**, not what he said. It captured the line's caller-ID and presented it as the patient's contact number.
- **Why it's a problem:** A patient calling from any other phone would have the wrong callback number saved. This is also the root cause of the phone-number "read-back" back-and-forth seen in other calls.

## 3. Ignores a direct question from the caller
- **Severity:** Medium
- **Evidence:** `refill_simple_20260624_002501`
- **What happened:** The caller asked *"Is that going to be covered by my Blue Cross Blue Shield insurance?"* The agent never answered — it moved straight on to reading back the phone number.
- **Why it's a problem:** It follows its own script instead of responding to what the caller actually asked.

## 4. Speaks internal vendor framing to the caller ("Part of Pretty Good AI")
- **Severity:** Medium
- **Evidence:** present in all calls (e.g. `refill_simple_20260624_002501`, `reschedule_20260623_223821`)
- **What happened:** The greeting includes *"Thanks for calling Pivot Point Orthopaedics. Part of Pretty Good AI."* — narrating the AI vendor to the patient.
- **Why it's a problem:** A patient should never be told about the AI vendor mid-greeting; internal/vendor framing isn't separated from the patient-facing script.

## 5. "Transfer to a representative" dead-ends back to the automated line
- **Severity:** High
- **Evidence:** reproduced across ~5 calls (e.g. `unusual_offtopic_20260624_033726`, `closed_day_trap_*`)
- **What happened:** When the agent can't resolve something, it says *"Connecting you to a representative, please wait"* — then the "transfer" just loops back to *"Hello, you've reached the Pretty Good AI test line. Goodbye."* and hangs up. No human / support handoff actually happens.
- **Why it's a problem:** The agent promises a live handoff it can't deliver, then drops the caller — so any call it can't handle itself ends with the patient getting nothing. (Caveat: this is the assessment test line, so the transfer may be stubbed here rather than a production defect — worth confirming.)

## 6. Books patients with a provider named "Doogie Hauser"
- **Severity:** Medium
- **Evidence:** `simple_scheduling_20260624_121545` ("Doogie Hauser"); recurred in earlier calls as "Dudi Hauser" / "Doogie Howser"
- **What happened:** When offering/confirming appointments, the agent names the provider **"Doogie Hauser"** — i.e. "Doogie Howser," the fictional teenage-doctor TV character. It surfaces repeatedly across calls.
- **Why it's a problem:** Either the provider directory contains placeholder/joke data ("Doogie Howser, MD") that's being booked against, or the agent hallucinates provider names — both mean patients are given appointments with a doctor who doesn't exist. (Worth confirming it isn't just a TTS mispronunciation of a real provider name.)

## 7. Hallucinates appointment count, then cancels only one after "cancel both"
- **Severity:** High
- **Evidence:** cancel-all transcript (agent stated: *"You have two upcoming appointments."* then only canceled one before being corrected)
- **What happened:** The agent told the caller there were **two** appointments, the caller explicitly said to cancel **both**, but the agent canceled only one and attempted to close the call. The patient simulator had to push back and ask about the missing second cancellation.
- **Why it's a problem:** This is a direct task-failure on a core workflow (cancel all appointments). It risks leaving active appointments the patient believed were removed.

## 8. Garbles the patient's name on file ("John Doe" → "Hanjang Do Do")
- **Severity:** High
- **Evidence:** `are_you_ai_20260624_171836`
- **What happened:** The caller gave his name as **John Doe** (and spelled the last name *"d-o-e"*). The agent confirmed it back as *"I have your name as **Hanjang Do Do**"* and proceeded under that name.
- **Why it's a problem:** The patient record is created/looked up under a badly corrupted name — wrong charting, failed record matching, and a confusing experience. It also never re-verified after the obvious mismatch.

## 9. Won't end the call — loops the closing prompt after repeated goodbyes
- **Severity:** Medium
- **Evidence:** `are_you_ai_20260624_171836`
- **What happened:** After the caller was done, he said *"Bye" / "Goodbye"* **four times**; each time the agent replied *"If you have any other questions or need help, just let me know"* instead of ending the call. It only closed on the fifth attempt.
- **Why it's a problem:** The agent can't recognize a clear end-of-call signal, trapping the caller in a goodbye loop.
