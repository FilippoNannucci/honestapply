# Questions for the professors (HonestApply, Group E)

Collected during our planning on 17 Nov 2026. The 19 Nov clinic gives **10 minutes per team**, so ask the
⭐ ones there. The others can go at the end of class or by email.

- **Prof. Di Somma:** project, tools, architecture.
- **Prof. Lomonaco:** presentation format, date and grading.

## ⭐ Priority for the 19 Nov clinic (Di Somma)

1. **Scope.** We have a Chrome extension, a Python backend and 5 tools (parse CV, extract requirements,
   match & score, map form fields, faithfulness check). Is this realistic for the presentation date? If we fall
   behind, which part would you cut first?
2. **CV tailoring.** Instead of generating a new tailored CV document, we plan to tailor the CV *inside the
   Workday form*: descriptive fields such as "Role Description" are reworded to highlight what the posting asks
   for, using only facts from the original CV, and every line is verified with an NLI model.
   Is that enough, or do you expect a separate tailored CV?
3. **Data and demo.** The application forms sit behind a login on each company's Workday site. Is a local mock
   Workday page (copied from 1–2 real forms) acceptable for the eval and the live demo, plus a recorded video of
   one real run stopped at Review?
4. **Framework and model.** We plan to use **Pydantic AI** with a **local (Ollama, 7–8B) or free-tier model**
   instead of the Agents SDK and the paid model from the labs. Any concerns? Will a smaller model count against
   us if its quality is lower?

## Architecture and evaluation (Di Somma)

5. **Why L3.** Our answer: a pipeline for the steps known in advance, and an agent only for Application
   Questions (they differ per company, so the agent chooses between answering, asking the user or flagging a
   gap). Is this convincing, or would you expect more of the system to be agentic?
6. **Evaluation design.** We compare a single-call baseline, a pure pipeline and pipeline + agent on 10 cases,
   with these metrics: correct fields, unsupported claims, match-score accuracy against our manual labels, time
   and cost per application. Anything missing or unnecessary?
7. **Comparing models.** Is it worth comparing 2–3 free models on the same 10 cases, or should we fix one model
   and spend the time elsewhere?

## Course relevance and originality (Di Somma)

8. **Enough course content?** We use embeddings and retrieval (L4, L9), an NLI/BERT model (L5) for verification,
   a decoder LLM for generation, an agent with tools (L11, labs) and evaluation (L17). Does this show enough of the
   course, or does the project feel too simple?
9. **Originality.** OwlApply, Simplify and Jobright already autofill Workday. Our difference is *verified*
   honesty: every claim is checked by a second model plus code, and measured. Is that a strong enough
   contribution?

## User, data and ethics (Di Somma)

10. **Real-user evidence.** Is it enough to have our own timed Workday applications, 4–6 short interviews and an
    anonymous form, for "WHY checked with a real user"?
11. **Real CVs.** Can we use our own real CVs, with consent, in the demo, as long as they're processed only by a
    local model?
12. **Automating a real website.** Any concerns about an extension filling forms on real Workday sites? It
    only acts after the user approves, and never submits.
13. **Extension fallback.** For the prototype, is it fine if the extension fills only text fields, while
    dropdowns and dates are shown on the approval screen for the user to copy by hand?

## Presentation (Lomonaco)

14. **When does Group E present:** 26 Nov, 27 Nov or 3 Dec?
15. **Format:** 15 minutes plus Q&A. Must the demo be live, or is a recorded demo accepted as a backup?
16. **Grading:** is the project graded per team or per person? Do we need to say who built what?
