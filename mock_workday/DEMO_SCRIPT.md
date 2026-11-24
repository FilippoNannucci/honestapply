# Demo script for 3 Dec (first draft, 24 Nov)

The live part of the presentation: the extension on the mock Workday page with the stub backend. About 4 minutes.
Left column: what to do. Right column: what to say. Sentences in **bold** are the limits we state openly.

## Before the talk
1. Two terminals in the project folder:
   `uv run python -m http.server 8080 --bind 127.0.0.1 --directory mock_workday` and `uv run python mock_workday/stub_backend.py`.
2. Chrome: HonestApply loaded and pinned; panel closed. In the panel, "Your CV file" already holds the fictional CV;
   "Forget saved answers" clicked, so no old answer shows up.
3. One tab on http://127.0.0.1:8080/job.html, reloaded with Cmd+Shift+R. Zoom so that the last row can read the panel.
4. Dry run once: `uv run --no-project --with playwright python extension/test_panel.py` must end with the table of numbers.
5. Backup: a screen recording of this same run, ready in another window.

## The run
| Do | Say |
|---|---|
| Show the posting. Open the panel. | "A fictional posting on a page built like Workday. The panel says which CV the backend has loaded." |
| Click **Check my fit**. Wait about 2 s (30 to 45 s with the real model). | "The posting goes to our local backend. The model reads it, the code computes the score." |
| Point at 80% / 67%, open one requirement, point at the gap. | "Every judgement cites the CV line it rests on. German C1 is required and is not in the CV: it is shown as a gap, not hidden." |
| Click **Yes** to "Apply?". The form opens. | "Nothing happens before this answer. With No, it stops." |
| **Propose values** on My Information. | "It reads the fields of this step, opens each dropdown to see its real options, and asks for proposals." |
| Point at a proposal and its source. Type `linkedin` under "How Did You Hear About Us?". | "Each value shows where it comes from. This one is not in the CV, so it asks me." |
| Click **Write approved values**. | "One click approves what is ticked. Ten fields filled, one answered by me." |
| Click the page's **Save and Continue** yourself. | "**It cannot click this button. The code refuses it.**" |
| Propose and write on My Experience. Point at Skills. | "Dates, descriptions, the degree, the CV file. In Skills it found Python and SQL. **It did not pick Excel: Workday's list says Microsoft Excel, and choosing the closest entry would be inventing.**" |
| Stay on Skills one more second. | "**On the real Workday site this search cannot be driven by an extension, so Skills is left to the user there. Our mock is kinder on this point.**" |
| Save and Continue. Propose on Application Questions. | "These are not CV questions. It asks me, and it remembers my answers for the next application with the same question. One is a voluntary disclosure: blocked, never touched." |
| Type `yes`, `no`, write, then **Save my answers on this page**. | "Saved in my browser, never sent anywhere." |
| Save and Continue. Propose on Voluntary Disclosures. | "Here it refuses the whole step. It reads nothing." |
| Tick the consent yourself, Save and Continue. Show Review. | "**It stops at Review. Submit is mine.**" |

## If something goes wrong
- The panel says the backend is not running: start the stub, click Check my fit again.
- The panel was closed by mistake: reopen it, the posting and the decision are still there.
- Skills comes back empty with "the list showed nothing": click Write approved values a second time, and keep the Chrome window in front.
- Anything else: switch to the recording.

## Limits to say if asked
- **Add buttons:** it never adds a Work Experience or Education panel; the user does.
- **Real Workday:** reading the form, writing text and choosing in dropdowns were tried on one real step. Lists you search were not possible.
- **The numbers** come from one fictional CV on our mock: an example, not a statistic.
