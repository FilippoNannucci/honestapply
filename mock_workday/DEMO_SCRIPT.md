# Demo script for 3 Dec (draft, 25 Nov)

The live part of the presentation: the extension on the mock Workday page with the stub backend. About 4 minutes.
The stub replays fixed answers. Those of the Application Questions step were **recorded from the real backend** on 25 Nov
(the agent, `qwen3:8b` on this laptop, Giulia's fictional CV and saved answers): live that step takes about 1 minute, so we replay it.
Left column: what to do. Right column: what to say. Sentences in **bold** are the limits we state openly.

## Before the talk
1. Two terminals in the project folder:
   `uv run python -m http.server 8080 --bind 127.0.0.1 --directory mock_workday` and `uv run python mock_workday/stub_backend.py`.
2. Chrome: HonestApply loaded and pinned; panel closed. In the panel, "Your CV file" already holds `mock_workday/cv_01_giulia_rossi.pdf`, the fictional CV;
   "Forget saved answers" clicked, so no old answer of the panel shows up.
3. One tab on http://127.0.0.1:8080/job.html, reloaded with Cmd+Shift+R. Zoom so that the last row can read the panel.
4. Dry run once: `uv run --no-project --with playwright python extension/test_panel.py` must end with the table of numbers.
5. Backup: a screen recording of this same run, ready in another window.

## The run
| Do | Say |
|---|---|
| Show the posting. Open the panel. | "A fictional posting on a page built like Workday. The panel says which CV the backend has loaded." |
| Click **Check my fit**. Wait about 2 s (30 to 45 s with the real model). | "The posting goes to our local backend. The model reads it, the code computes the score." |
| Point at 80% / 67%, open one requirement, point at the gap. | "Every judgement cites the CV line it rests on. German C1 is required and is not in the CV: it is shown as a gap, not hidden." |
| Click **Yes** to "Apply?". The form opens. | "Nothing happens before this answer. With No, it stops. Workday asks how to apply: it takes Apply Manually by opening that link." |
| **Propose values** on My Information. | "It reads the fields of this step, opens each dropdown to see its real options, and asks for proposals." |
| Point at a proposal and its source. Type `linkedin` under "How Did You Hear About Us?". | "Each value shows where it comes from. This one is not in the CV, so it asks me." |
| Click **Write approved values**. | "One click approves what is ticked. Ten fields filled, one answered by me. 'Have you already worked here?' is proposed as No but not ticked: the CV lists no job there, and I am the one who confirms." |
| Click the page's **Save and Continue** yourself. | "**It cannot click this button. The code refuses it.**" |
| Save and Continue. Show My Experience: only "Add" buttons. Click **Propose values**. | "A real Workday form starts empty here. HonestApply asks our backend how many jobs, degrees and languages my CV has, and presses Add that many times: two, two and three. **These are the only buttons of the page it presses. It never deletes an entry and never presses Save.**" |
| Point at the three yellow "check this" lines: Skills and the two fields of study. | "Workday's lists have their own names: Microsoft Excel, not Excel. So before proposing, it looked in each list and asked our backend to choose among what the list really offers. **These arrive unticked, each with its reason: the name is not the one in my CV, so I am the one who confirms.**" |
| Tick them. Click **Write approved values**. Point at Skills. | "One click: dates, descriptions, the degrees, the languages, the CV file, and the skills with Workday's names." |
| Stay on Skills one more second. | "**We tried one real Workday site: the lists you search work there too, on the first step. Skills on a real site is not measured yet.**" |
| Save and Continue. Propose on Application Questions. | "These are not CV questions. Here an agent answers from two places: the CV and the answers I saved in earlier applications. These answers were recorded from our real backend: live it takes about a minute." |
| Point at the work permit: "Yes", ticked. | "Same question as one I already answered, for a job in the same country: it reuses my answer and shows it." |
| Point at the three yellow "check this" lines, one at a time. | "**These three are not ticked, and each says why.** Non-compete: I saved it for a question worded differently. Close relative: I gave that answer for another company. German C1: the CV does not list it, so it proposes No. Nothing unsure is approved by default." |
| Tick the German one. Point at "Why are you interested". | "The motivation question is left to me: neither the CV nor my saved answers say it. It never writes a motivation for me." |
| Point at the disability question. Click **Write approved values**. | "A voluntary disclosure: blocked by code, never read by the model. Only what I ticked was written." |
| Save and Continue. Propose on Voluntary Disclosures. | "Here it refuses the whole step. It reads nothing." |
| Tick the consent yourself, Save and Continue. Show Review. | "**It stops at Review. Submit is mine.**" |

## If something goes wrong
- The panel says the backend is not running: start the stub, click Check my fit again.
- The panel was closed by mistake: reopen it, the posting and the decision are still there.
- Skills comes back empty with "the list showed nothing": click Write approved values a second time, and keep the Chrome window in front.
- Anything else: switch to the recording.

## Limits to say if asked
- **Add buttons:** it presses Add only in Work Experience, Education and Languages, up to the number of entries in the CV, and only where the section's title is in English or Italian. Certifications and Websites are left to the user.
- **Real Workday:** one real site, the My Information step, fictional data, nothing saved: 15 of 16 fields filled after one click. The other steps are not measured yet.
- **The numbers** come from one fictional CV on our mock: an example, not a statistic.
