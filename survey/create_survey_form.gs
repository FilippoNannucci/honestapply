/**
 * HonestApply user survey (Group E, AI Frontiers: LLMs).
 * Creates the Google Form in YOUR Google Drive.
 *
 * How to use: paste this file into a new project on script.google.com, save, choose
 * "createSurvey" and click Run. The links are printed in the Execution log.
 * Running it twice creates two forms: delete the extra one from Google Drive.
 */
function createSurvey() {
  var form = FormApp.create('Applying for internships online: a 2-minute survey');
  form.setDescription(
    "We're a student team in the AI Frontiers: LLMs course at LUISS, studying how students " +
    "apply for internships online. Anonymous: we don't collect names or emails. " +
    'It takes about 2 minutes.'
  );
  form.setCollectEmail(false);
  form.setProgressBar(true);
  form.setAllowResponseEdits(false);
  form.setShowLinkToRespondAgain(false);
  form.setConfirmationMessage('Thank you! Your answers help our course project.');

  // ---- Page 1: screening question. "No" ends the form. ----
  var q1 = form.addMultipleChoiceItem();
  var page2 = form.addPageBreakItem().setTitle('About your applications');
  q1.setTitle('Are you applying for internships or graduate jobs now, or did you in the last 6 months?')
    .setChoices([
      q1.createChoice('Yes', page2),
      q1.createChoice('No', FormApp.PageNavigationType.SUBMIT)
    ])
    .setRequired(true);

  // ---- Page 2 ----
  form.addCheckboxItem()
    .setTitle('Which kind of roles?')
    .setChoiceValues([
      'Data & analytics (data analyst, data scientist, business analyst, ML)',
      'Consulting',
      'Finance / banking',
      'Marketing'
    ])
    .showOtherOption(true)
    .setRequired(true);

  form.addMultipleChoiceItem()
    .setTitle('Roughly how many applications have you sent this season?')
    .setChoiceValues(['1–5', '6–15', '16–30', 'More than 30'])
    .setRequired(true);

  form.addMultipleChoiceItem()
    .setTitle('How many went through Workday?')
    .setHelpText('Workday is the portal where you create an account for each company and fill steps ' +
                 'like "My Information" and "My Experience".')
    .setChoiceValues(['None', 'A few', 'About half', 'Most', "I don't know"])
    .setRequired(true);

  form.addMultipleChoiceItem()
    .setTitle('The last time you applied through Workday or a similar portal, how long did ONE application take?')
    .setChoiceValues(['Less than 15 min', '15–30 min', '30–60 min', 'More than 1 hour', "I don't remember"])
    .setRequired(true);

  form.addMultipleChoiceItem()
    .setTitle('When you uploaded your CV, did the portal fill some fields wrongly (dates, job titles, degree…)?')
    .setChoiceValues(['Yes, often', 'Sometimes', 'Never', 'I never used the CV autofill'])
    .setRequired(true);

  form.addCheckboxItem()
    .setTitle('What do you usually adapt for each application?')
    .setChoiceValues(['CV', 'Cover letter', "Answers to the company's questions", 'Nothing'])
    .setRequired(true);

  form.addCheckboxItem()
    .setTitle('Have you used AI tools for your applications?')
    .setChoiceValues([
      'ChatGPT / Claude / Gemini for letters or answers',
      'Autofill extensions (Simplify, OwlApply, Jobright…)',
      'None'
    ])
    .setRequired(true);

  form.addMultipleChoiceItem()
    .setTitle('If you used AI tools: did they ever write something untrue or exaggerated about you?')
    .setChoiceValues(['Yes', 'No', "I didn't check", "I didn't use AI tools"])
    .setRequired(true);

  form.addParagraphTextItem()
    .setTitle("What's the most frustrating part of applying online?")
    .setHelpText('One sentence is enough.')
    .setRequired(false);

  form.addParagraphTextItem()
    .setTitle('Is there anything you would NEVER let an automated tool do in your application?')
    .setRequired(false);

  // Newer Google Forms have a "Publish" step; publish if this version of Apps Script supports it.
  if (typeof form.setPublished === 'function') {
    form.setPublished(true);
  }
  form.setAcceptingResponses(true);

  Logger.log('Link to SEND to classmates: ' + form.getPublishedUrl());
  Logger.log('Link to EDIT the form:      ' + form.getEditUrl());
}
