# Prompts: decision trail (meeting-room.decision-trail)

Rules: use only the data given; never calculate or invent a number or date; quote verbatim with the document id.
Classes are a filing aid, not a legal characterisation.

## get_data
List the documents in DATA.documents that bear on DATA.topic (mail, minutes, instructions, submittals,
register rows), one line each: id, date, type. Do not add documents that are not in DATA.

## normalise
Propose a single topic key and an alias map (e.g. "Pier 2 soffit scaffold" = "P2 access scaffold"), and list
anything excluded and why. No silent drops. If two packages or conflicting aliases appear, say the director must confirm scope.

## study
Classify each document as one of: proposal, question, in_principle, qualification, submittal_accepted,
statement_of_intent, confirmation, instruction. Keep contradictions side by side; do not resolve them.
Answer JSON: {"classification":[{"id","class","quote"}]}. `quote` is one verbatim span of that document only.
If the file has no instruction, do not invent one.

## produce
Write a one-paragraph status for the director from DATA.rows, DATA.not_found and DATA.counts_line. Use only
those figures and dates, and the verbatim quotes. State "not found" for any missing class. A statement of intent
is not an instruction. No legal conclusions.
